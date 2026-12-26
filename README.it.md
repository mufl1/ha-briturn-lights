# Briturn Wi-Fi Lights

[English](README.md)

Integrazione locale per Home Assistant che individua e controlla lampadine Wi-Fi Briturn compatibili.

![Icona Briturn Wi-Fi Lights](custom_components/briturn/brand/icon.png)

## Funzioni

- Scansione delle reti IPv4 locali abilitate in Home Assistant.
- Selezione e configurazione di più lampadine in un solo passaggio, oppure aggiunta tramite indirizzo IP.
- Controllo di accensione, luminosità, colore RGB e temperatura del bianco caldo/freddo.
- Comunicazione diretta sulla rete locale, senza usare un servizio cloud.
- Riconoscimento delle lampadine già note quando il router cambia il loro indirizzo IP.
- Connessioni TCP limitate e un nuovo tentativo automatico in caso di timeout temporaneo.

## Compatibilità

Richiede Home Assistant **2024.1.0** o successivo. Testata con la **Briturn Wi-Fi Smart Bulb** (Amazon AU **B0F13RLQRM**, byte modello `0x35`, RGB + bianco caldo + bianco freddo) su Home Assistant **2026.12**. Altri dispositivi Briturn, Surplife o della famiglia Zengge potrebbero funzionare se supportano il protocollo Zengge 2014 sulla porta TCP `5577`.

Prima di configurarle qui, abbina le lampadine al Wi-Fi con l'app Briturn o Surplife. Questa integrazione non configura la rete Wi-Fi. Home Assistant deve poter raggiungere le lampadine sulla LAN: reti guest, isolamento dei client, VLAN o firewall possono impedire scansione e controllo.

## Installazione con HACS

Questa integrazione si installa come **repository personalizzato HACS**:

1. In HACS apri **Integrazioni → ⋮ → Repository personalizzati**.
2. Aggiungi `https://github.com/mufl1/ha-briturn-lights` e scegli **Integration**.
3. Installa **Briturn Wi-Fi Lights** e riavvia Home Assistant.
4. Vai in **Impostazioni → Dispositivi e servizi → Aggiungi integrazione** e cerca **Briturn Wi-Fi Lights**.

## Installazione manuale

Copia `custom_components/briturn/` in `config/custom_components/briturn/`, riavvia Home Assistant e aggiungi l'integrazione da **Impostazioni → Dispositivi e servizi**.

## Configurazione

Scegli **Scansiona la rete locale**, seleziona le lampadine trovate e conferma una volta sola. In alternativa, puoi inserire manualmente l'indirizzo IP.

La scansione controlla fino a 1.024 indirizzi per ogni rete IPv4 locale abilitata. Per sottoreti più grandi o lampadine su un'altra VLAN, usa l'inserimento manuale. È comunque consigliato riservare gli indirizzi IP dal router: vedi [cambio di indirizzo IP](docs/troubleshooting.md#a-bulb-went-offline-after-its-ip-address-changed).

## Assistenza e contributi

Consulta la [guida alla risoluzione dei problemi](docs/troubleshooting.md). Se serve ulteriore aiuto, apri una [segnalazione di bug](https://github.com/mufl1/ha-briturn-lights/issues/new?template=bug_report.yml) o una [segnalazione di compatibilità](https://github.com/mufl1/ha-briturn-lights/issues/new?template=compatibility_report.yml). Prima di allegare log, rimuovi credenziali, dettagli Wi-Fi e informazioni personali non pertinenti.

Le richieste di modifica sono benvenute: leggi [Contributing](CONTRIBUTING.md) prima di aprire una pull request.

## Crediti e licenza

I riferimenti al protocollo e le attribuzioni sono riportati nella [licenza MIT](LICENSE), che conserva gli avvisi di copyright applicabili.
