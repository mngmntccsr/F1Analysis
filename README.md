# F1 Lab

Pagina unica (`index.html`) per studiare telemetria e sessioni F1 e generare previsioni di Qualifica e Gara.
Dati: [OpenF1](https://openf1.org), gratuito, senza chiave.

## Perché serve GitHub Actions
Il browser non può leggere direttamente OpenF1 da GitHub Pages (blocco CORS). Quindi un'azione automatica di GitHub scarica i dati
al posto del browser e li salva nella cartella `data/` del repository: la pagina li legge da lì. Nessun servizio esterno.

## Cosa viene salvato
Per ogni sessione conclusa: piloti, giri, settori, gomme, meteo, risultato, giri cancellati e la telemetria + posizione GPS del **giro migliore valido** di ogni pilota.
La telemetria di altri giri non è disponibile (pesa troppo per il repository). Ogni stagione occupa circa 50-100 MB.

## Schede
Risultati, Giri (clic su un punto: tempo, mescola, età gomma), Gomme, Telemetria con replay sul tracciato, Confronto tra 2-3 piloti, Meteo, Previsioni
(Qualifica, Gara, testa a testa, backtest sui weekend passati).
