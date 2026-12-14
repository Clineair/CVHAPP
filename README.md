# CVHAPP

## Streamlit secrets

Add secrets in Streamlit Cloud under **App settings > Secrets**. Paste a TOML block. Do not commit key values.

Heli2's Ecowitt station (GW2000B hub, WS90 array) fills the BNSF weather log when these three names are set. If `ECOWITT_MAC_HELI2` is left out, the app uses `7C:D5:44:13:FF:0B`. If the two keys are missing, the log keeps using the nearest weather.

```toml
ECOWITT_APPLICATION_KEY = "paste-application-key"
ECOWITT_API_KEY = "paste-api-key"
ECOWITT_MAC_HELI2 = "7C:D5:44:13:FF:0B"
```
