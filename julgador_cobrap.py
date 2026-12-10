import os, re
import librosa
import numpy as np
from scipy.spatial.distance import cdist

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PASTA_BASE_PARTITURA = os.path.join(BASE_DIR, "notas_partitura")

def ordem_natural(texto):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r'(\d+)', texto)]

def extrair_vetor(y, sr, eh_curio=False):
    f_min = 1100 if eh_curio else 1800
    f_max = 7500 if eh_curio else 10000
    stft = np.abs(librosa.stft(y))
    stft[librosa.fft_frequencies(sr=sr) < f_min, :] = 0
    mel = librosa.feature.melspectrogram(S=stft**2, sr=sr, n_mels=40, fmin=f_min, fmax=f_max)
    voz = max(1.2, min(2.0, 2.0 - (np.mean(librosa.feature.spectral_flatness(S=stft + 1e-6)) * 10.0)))
    return mel.T, voz

def carregar_banco_mestres(subpasta_categoria="GOIANO", eh_curio=False):
    pasta_cat = os.path.join(PASTA_BASE_PARTITURA, subpasta_categoria)
    if not os.path.exists(pasta_cat):
        pasta_cat = PASTA_BASE_PARTITURA
    banco = {}
    for raiz, dirs, arquivos in os.walk(pasta_cat):
        dirs.sort(key=ordem_natural)
        arqs_audio = sorted([f for f in arquivos if f.lower().endswith(('.wav', '.mp3'))], key=ordem_natural)
        if not arqs_audio:
            continue
        nome_mestre = os.path.basename(raiz)
        if nome_mestre.upper() == subpasta_categoria.upper():
            nome_mestre = f"Mestre_{subpasta_categoria}"
        for idx, f in enumerate(arqs_audio, 1):
            caminho_arq = os.path.join(raiz, f)
            if os.path.getsize(caminho_arq) < 1000:
                continue
            y, sr = librosa.load(caminho_arq, sr=22050, mono=True)
            y_limpo, _ = librosa.effects.trim(y, top_db=30)
            ass, _ = extrair_vetor(y_limpo, sr, eh_curio=eh_curio)
            banco.setdefault(idx, []).append((nome_mestre, os.path.splitext(f)[0], ass))
    return banco

def agrupar_eventos(y, sr):
    brutos = librosa.effects.split(y, top_db=30, frame_length=2048, hop_length=512)
    if len(brutos) == 0:
        return []
    agr = [list(brutos[0])]
    for ini, fim in brutos[1:]:
        if (ini - agr[-1][1]) / sr < 1.0:
            agr[-1][1] = fim
        else:
            agr.append([ini, fim])
    return agr

def buscar_melhor_mestre(lista_mestres_nota, trecho, pos_rel):
    melhor_custo, melhor_mestre, nome_nota = 1.0, "-", lista_mestres_nota[0][1]
    for nome_m, _, ass_nota in lista_mestres_nota:
        tot, tam = len(trecho), len(ass_nota)
        centro, margem = int(pos_rel * tot), int(tot * 0.45)
        busca = trecho[max(0, centro - margem):min(tot, centro + tam + margem)]
        if len(busca) < max(3, int(tam * 0.4)):
            continue
        for esc in [0.75, 1.0, 1.15]:
            te = max(3, int(tam * esc))
            for i in range(0, max(1, len(busca) - int(te * 0.65))):
                ped = busca[i : i + te]
                if len(ped) < max(3, int(te * 0.5)):
                    continue
                dist = np.nan_to_num(cdist(ass_nota, ped, metric='cosine'), nan=1.0)
                D, wp = librosa.sequence.dtw(C=dist)
                custo = D[-1, -1] / len(wp)
                if custo < melhor_custo:
                    melhor_custo, melhor_mestre = custo, nome_m
    return melhor_custo, melhor_mestre, nome_nota

def avaliar_quem_mestres(lista_mestres_fim, trecho_ass, y_trecho, sr):
    melhor_custo, frame_fim, melhor_m = 1.0, int(len(trecho_ass) * 0.65), "-"
    ini_f = int(len(trecho_ass) * 0.65)
    final_ass = trecho_ass[ini_f:]
    if len(final_ass) < 3:
        return 1.0, 0, len(trecho_ass), "-"
    for nome_m, _, ass_fim in lista_mestres_fim:
        um_quem = ass_fim[:max(4, len(ass_fim) // 3)]
        tam = len(um_quem)
        for esc in [0.65, 0.85, 1.0]:
            te = max(3, int(tam * esc))
            for i in range(0, max(1, len(final_ass) - te + 1)):
                dist = np.nan_to_num(cdist(um_quem, final_ass[i : i + te], metric='cosine'), nan=1.0)
                D, wp = librosa.sequence.dtw(C=dist)
                custo = D[-1, -1] / len(wp)
                if custo < melhor_custo:
                    melhor_custo, frame_fim, melhor_m = custo, ini_f + i + te, nome_m
    if melhor_custo > 0.49:
        return melhor_custo, 0, len(trecho_ass), "-"
    y_final = y_trecho[int(len(y_trecho) * 0.68):]
    golpes = len(librosa.onset.onset_detect(y=y_final, sr=sr, backtrack=False, delta=0.12, wait=4))
    return melhor_custo, golpes, frame_fim, melhor_m

def detectar_cortes_reais_quem(ass_total, lista_mestres_fim, dur_min_ciclo=3.8):
    tot_frames = len(ass_total)
    frames_min_ciclo = int(dur_min_ciclo * 22050 / 512)
    if tot_frames < int(frames_min_ciclo * 1.6):
        return [tot_frames]

    scores = np.ones(tot_frames)
    for _, _, ass_fim in lista_mestres_fim:
        molde = ass_fim[:max(6, int(len(ass_fim) * 0.65))]
        tm = len(molde)
        for i in range(0, tot_frames - tm, 2):
            dist = np.nan_to_num(cdist(molde, ass_total[i : i + tm], metric='cosine'), nan=1.0)
            D, wp = librosa.sequence.dtw(C=dist)
            c = D[-1, -1] / len(wp)
            if c < scores[i + tm]:
                scores[i + tm] = c

    cortes, pos = [], frames_min_ciclo
    while pos < tot_frames - int(frames_min_ciclo * 0.6):
        jan_ini, jan_fim = max(frames_min_ciclo, pos - 25), min(tot_frames, pos + int(frames_min_ciclo * 0.65))
        trecho_sc = scores[jan_ini:jan_fim]
        if len(trecho_sc) > 0 and np.min(trecho_sc) < 0.36:
            melhor_f = jan_ini + int(np.argmin(trecho_sc))
            while melhor_f + 4 < tot_frames and scores[melhor_f + 4] < 0.36:
                melhor_f += 4
            cortes.append(melhor_f)
            pos = melhor_f + frames_min_ciclo
        else:
            pos += int(frames_min_ciclo * 0.5)
    cortes.append(tot_frames)
    return cortes
