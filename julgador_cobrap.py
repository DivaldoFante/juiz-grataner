import os, warnings
from datetime import datetime, timezone, timedelta
import librosa
import numpy as np
from motor_acustico import extrair_vetor, carregar_banco_mestres, agrupar_eventos, buscar_melhor_mestre, avaliar_quem_mestres, detectar_cortes_reais_quem

warnings.filterwarnings("ignore")

FUSO_BR = timezone(timedelta(hours=-3))
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PASTA_SUMULAS = os.path.join(BASE_DIR, "sumulas_geradas")
os.makedirs(PASTA_SUMULAS, exist_ok=True)

def avaliar_canto_flauta(ty, sr, voz_bruta):
    stft = np.abs(librosa.stft(ty))
    stft[librosa.fft_frequencies(sr=sr) < 1800, :] = 0
    centroide = librosa.feature.spectral_centroid(S=stft + 1e-6, sr=sr)[0]
    c_ativo = centroide[centroide > 1800]
    var_hz = np.std(c_ativo) if len(c_ativo) > 5 else 0.0
    dur = librosa.get_duration(y=ty, sr=sr)
    n_mel = min(4.0, (min(var_hz, 650.0) / 650.0) * 3.0 + (1.0 if dur >= 3.2 else 0.4))
    taxa = len(librosa.onset.onset_detect(y=ty, sr=sr, delta=0.22, wait=6)) / max(1.0, dur)
    n_pur = max(0.0, min(2.0, 2.0 - max(0.0, (taxa - 2.2) * 0.45)))
    n_and = 2.0 if dur >= 3.0 else max(0.8, (dur / 3.0) * 2.0)
    n_voz = max(0.0, min(2.0, (voz_bruta - 0.95) * 2.4))
    return n_mel, n_pur, n_and, n_voz, f"Variacao: {var_hz:.0f}Hz | Pureza: {n_pur:.2f}/2.0 | Dur: {dur:.2f}s"

def avaliar_bloco(bloco, y_bloco, sr, banco, modo="GOIANO", rep=False):
    linhas, soma, faltas, imp, desc, mot, fim_q = [], 0.0, 0, 0, False, "", len(bloco)
    todos = sorted(banco.keys())
    ult = todos[-1]
    eh_mog, eh_cur = (modo == "MOGIANA"), (modo == "CURIO_PRAIA")
    indices = [k for k in todos if k > (2 if eh_mog else 1)] if rep else todos
    obrig = [1, 3, 8, 10, ult] if eh_cur else ([3, 4, 8, 9, ult] if eh_mog else [3, 5, ult])
    lbl_fim = "batidas praia" if eh_cur else "'quem'"
    msg_desc = "Menos de 2 Batidas de Praia no fechamento" if eh_cur else "Ausencia na divisao quem-quem-quem"
    ent_ok = True

    for pos_i, num in enumerate(indices):
        tag = " [OBRIG]" if num in obrig else ""
        if num == ult:
            custo, qtd, fim_q, ref_m = avaliar_quem_mestres(banco[ult], bloco, y_bloco, sr)
            nome_n = banco[ult][0][1]
            lim_fim = 0.49 if eh_cur else 0.41
            piso_fim = 0.36 if eh_cur else 0.30
            if qtd < 2 or custo > lim_fim:
                nota, st, desc, mot = 0.0, f"DESCLASSIFICADO ({qtd} {lbl_fim})", True, msg_desc
            else:
                bonus = min(0.5, (qtd - 2) * 0.15) if eh_cur else 0.0
                nota = max(0.0, min(10.0, 10.0 - max(0.0, (custo - piso_fim) * 45.0) + bonus))
                st = f"OK ({qtd}x {lbl_fim} | Ref:{ref_m})" if nota >= 7.5 else f"SUJO ({qtd}x {lbl_fim} | Ref:{ref_m})"
                if nota < 7.5: imp += 1
        else:
            custo, ref_m, nome_n = buscar_melhor_mestre(banco[num], bloco, pos_i / max(1, len(indices)))
            if custo > 0.45:
                nota, st, faltas = 0.0, "FALTOU/ERROU", faltas + 1
                if num == 1 and not rep: ent_ok = False
                if num in obrig: imp += 1.5
            else:
                nota = max(0.0, min(10.0, 10.0 - max(0.0, (custo - 0.14) * 38.0)))
                if nota >= 7.5: st = f"OK (Ref:{ref_m})"
                elif nota >= 4.5: st = f"IMPRECISA (Ref:{ref_m})"; imp += 1
                else: st = f"SUJA/FALHA (Ref:{ref_m})"; imp += 1.5
        soma += nota
        linhas.append(f"    - {nome_n:<22}{tag:<8}: {nota:5.2f}/10 [{st} | Desvio:{custo:.3f}]")
    if desc:
        return 0.0, 0.0, 0.0, linhas, True, mot, fim_q, ent_ok
    med = soma / max(1, len(indices))
    return (med / 10.0) * 4.0, max(0.0, 2.0 - (faltas * 0.65) - (imp * 0.25)), max(0.0, (med / 10.0) * 2.0), linhas, False, "", fim_q, ent_ok

def fatiar_ciclos_reais(ass, ty, dur, banco, modo="GOIANO"):
    dur_min = 4.6 if modo == "MOGIANA" else (4.1 if modo == "CURIO_PRAIA" else 3.8)
    if dur <= (dur_min * 1.65):
        return [(ass, ty, False)]
    ult = sorted(banco.keys())[-1]
    cortes = detectar_cortes_reais_quem(ass, banco[ult], dur_min)
    ciclos, ini_f, min_fr = [], 0, int(3.2 * 22050 / 512)
    for idx_c, fim_f in enumerate(cortes):
        eh_rep = (idx_c > 0)
        if eh_rep and (fim_f - ini_f) < min_fr:
            continue
        eh_ultimo = (idx_c == len(cortes) - 1)
        fs, fe = (max(0, ini_f - 6) if eh_rep else 0), (len(ass) if eh_ultimo else min(len(ass), fim_f + 4))
        ys, ye = int(len(ty) * (fs / max(1, len(ass)))), int(len(ty) * (fe / max(1, len(ass))))
        ciclos.append((ass[fs:fe], ty[ys:ye], eh_rep))
        ini_f = fim_f
    return ciclos

def processar_julgamento(caminho_audio, dados_ficha):
    cat = dados_ficha["categoria"]
    eh_flauta = "Flauta" in cat
    eh_curio = "Curio" in cat or "Curió" in cat
    eh_pardo = "Pardo" in cat
    eh_mog = "Mogiana" in cat
    modo = "FLAUTA" if eh_flauta else ("CURIO_PRAIA" if eh_curio else ("MOGIANA" if eh_mog else "GOIANO"))
    y, sr = librosa.load(caminho_audio, sr=22050, mono=True, duration=900.0)
    tot_s = librosa.get_duration(y=y, sr=sr)
    eventos = agrupar_eventos(y, sr)
    chamadas = sum(1 for i, f in eventos if 0.15 <= (f - i) / sr < 2.2)
    cantos = [(i, f) for i, f in eventos if (f - i) / sr >= 2.2]
    rel, est_l, harm_l, and_l, voz_l, validos = [], [], [], [], [], 0
    c_val, e_val, c_rep_q, max_u, alerta = 0, 0, 0, 0, ""

    if eh_flauta:
        for idx, (ini, fim) in enumerate(cantos, 1):
            ty = y[ini:fim]
            _, vb = extrair_vetor(ty, sr)
            ef, hf, af, vf, det = avaliar_canto_flauta(ty, sr, vb)
            est_l.append(ef); harm_l.append(hf); and_l.append(af); voz_l.append(vf); validos += 1
            rel.append(f"\n  [CANTO FLAUTA #{idx} aos {int((ini/sr)//60):02d}:{int((ini/sr)%60):02d}] -> {det} | Nota: {(ef+hf+af+vf):.2f}/10.0")
        mod = "C - CANTO FLAUTA (MELODIA LIVRE)"
    else:
        banco = carregar_banco_mestres(modo, eh_curio=eh_curio)
        if not banco:
            return f"ERRO: Nenhuma nota mestre encontrada em notas_partitura/{modo}.", ""
        for idx, (ini, fim) in enumerate(cantos, 1):
            ty = np.pad(y[ini:fim], (0, int(0.25 * sr)), mode='constant')
            dur = (fim - ini) / sr
            ass, vb = extrair_vetor(ty, sr, eh_curio=eh_curio)
            qv = max(0.0, min(2.0, (vb - 0.95) * 2.4))
            ciclos = fatiar_ciclos_reais(ass, ty, dur, banco, modo)
            rel.append(f"\n  [CANTADA #{idx} aos {int((ini/sr)//60):02d}:{int((ini/sr)%60):02d} | Duracao: {dur:.2f}s | Modulos: {len(ciclos)}]")
            c_seq, m_rep = 0, 0
            for c_i, (ca, cy, er) in enumerate(ciclos, 1):
                ec, hc, ac, lc, dc, mc, _, eok = avaliar_bloco(ca, cy, sr, banco, modo, er)
                ret = "TE TE / CORPO" if eh_curio else ("TI QUE TI" if eh_mog else "TI-TCHE-QUI")
                tit = f"MODULO DE ENTRADA ({len(banco)} BLOCOS)" if not er else f"MODULO REPETICAO #{c_i-1} (RETORNO {ret})"
                rel.append(f"\n    >>> {tit} <<<\n" + "\n".join(lc))
                if dc: rel.append(f"\n    -> DESCLASSIFICADO ({mc})\n")
                else:
                    est_l.append(ec); harm_l.append(hc); and_l.append(ac)
                    if not er:
                        voz_l.append(qv); c_val += 1
                        if eok: e_val += 1
                    else: m_rep += 1
                    validos += 1; c_seq += 1
            max_u = max(max_u, c_seq)
            if m_rep >= (4 if eh_pardo else 5): c_rep_q += 1
        if eh_curio:
            pct = (e_val / c_val * 100.0) if c_val > 0 else 0.0
            if c_val > 0 and pct < 50.0:
                alerta = f" [FORA DE REGULAMENTO - Entrada Ti tui em {pct:.0f}% (< 50%)]"
            eh_rep = (c_rep_q >= 2) or (max_u >= (12 if eh_pardo else 15))
            mod = ("REPETIDOR" if eh_rep else "NAO REPETIDOR") + alerta
        else:
            p = "B" if eh_mog else "A"
            mod = f"{p}2 - COM REPETICAO" if (c_rep_q >= 1 or validos >= 6) else f"{p}1 - SEM REPETICAO"

    qe = sum(est_l)/len(est_l) if est_l else 0.0
    qh = sum(harm_l)/len(harm_l) if harm_l else 0.0
    qa = sum(and_l)/len(and_l) if and_l else 0.0
    qv = sum(voz_l)/len(voz_l) if voz_l else 0.0
    nd = validos / 25.0
    nf = 0.0 if alerta else (qe + qh + qa + qv + nd)
    sumula = (
        f"============================================================================\n"
        f"SUMULA OFICIAL GRATANER - {cat}\n"
        f"Data/Hora: {datetime.now(FUSO_BR).strftime('%d/%m/%Y %H:%M')} | Enquadramento: {mod}\n"
        f"Passaro: {dados_ficha['passaro']} | Anilha: {dados_ficha['anilha']}\n"
        f"Proprietario: {dados_ficha['proprietario']} | Tempo: {int(tot_s//60):02d}m {int(tot_s%60):02d}s | Chamadas: {chamadas}\n"
        f"----------------------------------------------------------------------------{''.join(rel)}\n"
        f"----------------------------------------------------------------------------\n"
        f"APURACAO OFICIAL GRATANER:\n"
        f"  a) Melodia / Partitura   (0 a 4.0) : +{qe:.2f}\n"
        f"  b) Coesao / Harmonia     (0 a 2.0) : +{qh:.2f}\n"
        f"  c) Andamento / Fluidez   (0 a 2.0) : +{qa:.2f}\n"
        f"  d) Voz Melodica/Maviosa  (0 a 2.0) : +{qv:.2f}\n"
        f"  (+) Nota Desempenho ({validos} cantos / 25): +{nd:.2f}\n"
        f"NOTA FINAL OFICIAL GRATANER          : {nf:.2f} pontos\n"
        f"============================================================================\n"
    )
    caminho_salvo = os.path.join(PASTA_SUMULAS, f"sumula_{modo}_{dados_ficha['passaro'].replace(' ', '_')}_{datetime.now(FUSO_BR).strftime('%H%M%S')}.txt")
    with open(caminho_salvo, "w", encoding="utf-8") as f:
        f.write(sumula)
    return sumula, caminho_salvo
