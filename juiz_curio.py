import librosa
import numpy as np
from scipy.spatial.distance import cdist

def avaliar_batidas_praia(lista_mestres_fim, trecho_ass, y_trecho, sr):
    melhor_custo, frame_fim, melhor_m = 1.0, int(len(trecho_ass) * 0.55), "-"
    ini_f = int(len(trecho_ass) * 0.50)
    final_ass = trecho_ass[ini_f:]
    if len(final_ass) < 3:
        return 1.0, 0, len(trecho_ass), "-"
    for nome_m, _, ass_fim in lista_mestres_fim:
        um_tue = ass_fim[:max(4, len(ass_fim) // 3)]
        tam = len(um_tue)
        for esc in [0.65, 0.85, 1.0]:
            te = max(3, int(tam * esc))
            for i in range(0, max(1, len(final_ass) - te + 1)):
                dist = np.nan_to_num(cdist(um_tue, final_ass[i : i + te], metric='cosine'), nan=1.0)
                D, wp = librosa.sequence.dtw(C=dist)
                custo = D[-1, -1] / len(wp)
                if custo < melhor_custo:
                    melhor_custo, frame_fim, melhor_m = custo, ini_f + i + te, nome_m
    if melhor_custo > 0.54:
        return melhor_custo, 0, len(trecho_ass), "-"
    y_final = y_trecho[int(len(y_trecho) * 0.52):]
    golpes = len(librosa.onset.onset_detect(y=y_final, sr=sr, backtrack=False, delta=0.10, wait=4))
    return melhor_custo, golpes, frame_fim, melhor_m

