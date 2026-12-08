import os, warnings
from datetime import datetime
import librosa
import numpy as np
from motor_acustico import extrair_vetor, carregar_banco_mestres, agrupar_eventos, buscar_melhor_mestre, avaliar_quem_mestres, detectar_cortes_reais_quem

warnings.filterwarnings("ignore")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PASTA_SUMULAS = os.path.join(BASE_DIR, "sumulas_geradas")
os.makedirs(PASTA_SUMULAS, exist_ok=True)


def avaliar_bloco(bloco, y_bloco, sr, banco, eh_mogiana=False, rep=False):
    linhas, soma_notas, faltas, imprecisas, desc, mot, fim_q = [], 0.0, 0, 0, False, "", len(bloco)
    todos_indices = sorted(banco.keys())
    ultimo_num = todos_indices[-1]
    indices = [k for k in todos_indices if k > (2 if eh_mogiana else 1)] if rep else todos_indices
    obrig = [3, 5, ultimo_num] if not eh_mogiana else [3, 4, 8, 9, ultimo_num]

    for pos_i, num in enumerate(indices):
        tag = " [OBRIG]" if num in obrig else ""
        if num == ultimo_num:
            custo, qtd, fim_q, ref_m = avaliar_quem_mestres(banco[ultimo_num], bloco, y_bloco, sr)
            nome_n = banco[ultimo_num][0][1]
            if qtd < 2 or custo > 0.39:
                nota, st, desc, mot = 0.0, f"DESCLASSIFICADO ({qtd} 'quem')", True, "Ausencia/falha na divisao quem-quem-quem"
            else:
                nota = max(0.0, min(10.0, 10.0 - max(0.0, (custo - 0.30) * 55.0)))
                st = f"OK ({qtd}x 'quem' | Ref:{ref_m})" if nota >= 7.5 else f"SUJO ({qtd}x 'quem' | Ref:{ref_m})"
                if nota < 7.5: imprecisas += 1
        else:
            custo, ref_m, nome_n = buscar_melhor_mestre(banco[num], bloco, pos_i / max(1, len(indices)))
            if custo > 0.44:
                nota, st, faltas = 0.0, "FALTOU/ERROU", faltas + 1
                if num in obrig: imprecisas += 1.5
            else:
                nota = max(0.0, min(10.0, 10.0 - max(0.0, (custo - 0.13) * 38.0)))
                if nota >= 7.5: st = f"OK (Ref:{ref_m})"
                elif nota >= 4.5: st = f"IMPRECISA (Ref:{ref_m})"; imprecisas += 1
                else: st = f"SUJA/FALHA (Ref:{ref_m})"; imprecisas += 1.5
        soma_notas += nota
        linhas.append(f"    - {nome_n:<22}{tag:<8}: {nota:5.2f}/10 [{st} | Desvio:{custo:.3f}]")
    if desc:
        return 0.0, 0.0, 0.0, linhas, True, mot, fim_q
    media_10 = soma_notas / max(1, len(indices))
    return (media_10 / 10.0) * 4.0, max(0.0, 2.0 - (faltas * 0.65) - (imprecisas * 0.25)), max(0.0, (media_10 / 10.0) * 2.0), linhas, False, "", fim_q

def fatiar_ciclos_reais(ass, ty, dur, banco, eh_mogiana=False):
    dur_min = 4.6 if eh_mogiana else 3.8
    if dur <= (dur_min * 1.65):
        return [(ass, ty, False)]
    ultimo_num = sorted(banco.keys())[-1]
    cortes_f = detectar_cortes_reais_quem(ass, banco[ultimo_num], dur_min)
    ciclos, ini_f = [], 0
    min_frames_rep = int(2.5 * 22050 / 512)
    for idx_c, fim_f in enumerate(cortes_f):
        eh_rep = (idx_c > 0)
        if eh_rep and (fim_f - ini_f) < min_frames_rep:
            continue
        f_start = max(0, ini_f - 6) if eh_rep else 0
        f_end = min(len(ass), fim_f + 4)
        y_start = int(len(ty) * (f_start / max(1, len(ass))))
        y_end = int(len(ty) * (f_end / max(1, len(ass))))
        ciclos.append((ass[f_start:f_end], ty[y_start:y_end], eh_rep))
        ini_f = fim_f
    return ciclos

def processar_julgamento(caminho_audio, dados_ficha):
    eh_mogiana = "Mogiana" in dados_ficha["categoria"]
    pasta_cat = "MOGIANA" if eh_mogiana else "GOIANO"
    banco = carregar_banco_mestres(pasta_cat)
    y, sr = librosa.load(caminho_audio, sr=22050, mono=True, duration=900.0)
    tot_s = librosa.get_duration(y=y, sr=sr)
    eventos = agrupar_eventos(y, sr)
    chamadas = sum(1 for i, f in eventos if 0.15 <= (f - i) / sr < 2.5)
    cantos = [(i, f) for i, f in eventos if (f - i) / sr >= 2.5]
    rel, est_l, harm_l, and_l, voz_l, validos, seq_4 = [], [], [], [], [], 0, 0

    for idx, (ini, fim) in enumerate(cantos, 1):
        ty = np.pad(y[ini:fim], (0, int(0.25 * sr)), mode='constant')
        dur = (fim - ini) / sr
        ass, voz_bruta = extrair_vetor(ty, sr)
        q_voz = max(0.0, min(2.0, (voz_bruta - 0.95) * 2.4))
        ciclos = fatiar_ciclos_reais(ass, ty, dur, banco, eh_mogiana)
        rel.append(f"\n  [CANTO #{idx} aos {int((ini/sr)//60):02d}:{int((ini/sr)%60):02d} | Duracao: {dur:.2f}s | Ciclos: {len(ciclos)}]")
        cantos_seq = 0
        for c_i, (c_ass, c_y, eh_rep) in enumerate(ciclos, 1):
            e_c, h_c, a_c, l_c, d_c, mt_c, _ = avaliar_bloco(c_ass, c_y, sr, banco, eh_mogiana, eh_rep)
            ret_txt = "TI QUE TI" if eh_mogiana else "TI-TCHE-QUI"
            tit = f"ABERTURA ({len(banco)} BLOCOS)" if not eh_rep else f"REPETICAO #{c_i-1} (RETORNO {ret_txt})"
            rel.append(f"\n    >>> {tit} <<<\n" + "\n".join(l_c))
            if d_c: rel.append(f"\n    -> DESCLASSIFICADO ({mt_c})\n")
            else:
                est_l.append(e_c); harm_l.append(h_c); and_l.append(a_c)
                if not eh_rep: voz_l.append(q_voz)
                validos += 1; cantos_seq += 1
        if cantos_seq >= 4: seq_4 += 1

    q_est = sum(est_l)/len(est_l) if est_l else 0.0
    q_har = sum(harm_l)/len(harm_l) if harm_l else 0.0
    q_and = sum(and_l)/len(and_l) if and_l else 0.0
    q_v = sum(voz_l)/len(voz_l) if voz_l else 0.0
    nota_desemp = validos / 25.0
    nota_final = q_est + q_har + q_and + q_v + nota_desemp
    pref = "B" if eh_mogiana else "A"
    mod = f"{pref}2 - COM REPETICAO" if (seq_4 >= 2 or validos >= 6) else f"{pref}1 - SEM REPETICAO"

    sumula = (
        f"============================================================================\n"
        f"SUMULA OFICIAL GRATANER - {dados_ficha['categoria']}\n"
        f"Data/Hora: {datetime.now().strftime('%d/%m/%Y %H:%M')} | Modalidade: {mod}\n"
        f"Passaro: {dados_ficha['passaro']} | Anilha: {dados_ficha['anilha']}\n"
        f"Proprietario: {dados_ficha['proprietario']} | Tempo: {int(tot_s//60):02d}m {int(tot_s%60):02d}s | Chamadas: {chamadas}\n"
        f"----------------------------------------------------------------------------{''.join(rel)}\n"
        f"----------------------------------------------------------------------------\n"
        f"APURACAO OFICIAL GRATANER:\n"
        f"  a) Estrutura / Partitura (0 a 4.0) : +{q_est:.2f}\n"
        f"  b) Harmonia / Coesao     (0 a 2.0) : +{q_har:.2f}\n"
        f"  c) Andamento / Execucao  (0 a 2.0) : +{q_and:.2f}\n"
        f"  d) Voz Melodica/Maviosa  (0 a 2.0) : +{q_v:.2f}\n"
        f"  (+) Nota Desempenho ({validos} cantos / 25): +{nota_desemp:.2f}\n"
        f"NOTA FINAL OFICIAL GRATANER          : {nota_final:.2f} pontos\n"
        f"============================================================================\n"
    )
    caminho_salvo = os.path.join(PASTA_SUMULAS, f"sumula_{pasta_cat}_{dados_ficha['passaro'].replace(' ', '_')}_{datetime.now().strftime('%H%M%S')}.txt")
    with open(caminho_salvo, "w", encoding="utf-8") as f:
        f.write(sumula)
    return sumula, caminho_salvo
