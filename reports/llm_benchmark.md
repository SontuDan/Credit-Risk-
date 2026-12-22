# Compararea modelelor locale pentru asistent

6 intrebari cu raspuns cunoscut; corect = cifrele coincid cu interogarea de referinta.

| Model | Raspunsuri corecte | Timp median / intrebare | Explicatie (s) | Coduri brute in explicatie | Factori pomeniti |
|---|---|---|---|---|---|
| qwen3:4b-instruct | 6/6 | 0.8 s | 1.15 | nu | 4/5 |
| qwen2.5:3b | 6/6 | 0.6 s | 0.74 | nu | 1/5 |
| llama3.2:3b | 2/6 | 0.69 s | 2.06 | nu | 3/5 |

## Explicatiile generate

**qwen3:4b-instruct**: Creditul dumneavoastră a fost refuzat din cauza clasei de risc a creditorului D, situației locative chirie, ratei dobanzii de 16,50 și a scopului creditului medical. În același timp, avem ca factor favorabil mediul de rezidență urban.

**qwen2.5:3b**: Pentru decizia noastră referitoare la decuzirea creditului, factorii din listele noastre de factori de risc și de factori favorabile sunt următores: clasă de risc a creditorului "D", și mediul de resedinta urban.

**llama3.2:3b**: Prezenta decizie de refuzare a creditului a fost luate în urma analizei detaliate a informațiilor furnizate de către dvs. Iată motivul pentru care a fost refuzat creditul:

- Clasa de risc a creditorului a fost clasificată ca "D", ceea ce indică un nivel ridicat de risc pentru creditor.
- Situarea locativă a fost identificată ca fiind "chirie", ceea ce poate afecta capacitatea dvs. de a plăti rata de credit în mod regulat.
- Rata dobanzii a fost de 16,50%, ceea ce este relativ ridicată în comparație cu standardele de interes pe piața financiară.

Din punct de vedere al factorilor favorabili, nu au fost identificate niciunul în această situație.
