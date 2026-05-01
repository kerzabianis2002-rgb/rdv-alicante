import requests
import time
import logging
from datetime import datetime

# ============================================================
#  CONFIGURATION
# ============================================================
TELEGRAM_TOKEN = "8280519362:AAHyV3RjmQe9YliN_2jmAbFxbkKVxqYq1xo"
TELEGRAM_CHAT_ID = "6265234770"

# Paramètres ICP Plus - Alicante / Toma de huellas TIE
PROVINCE_CODE = "03"       # Alicante
TRAMITE_CODE  = "4010"     # Toma de huellas - TIE

CHECK_INTERVAL = 60        # secondes entre chaque vérification

# ============================================================
#  LOGGING
# ============================================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("rdv_checker.log"),
        logging.StreamHandler()
    ]
)
log = logging.getLogger(__name__)

# ============================================================
#  TELEGRAM
# ============================================================
def send_telegram(message: str) -> bool:
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    try:
        r = requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "HTML"}, timeout=10)
        r.raise_for_status()
        return True
    except Exception as e:
        log.error(f"Telegram error: {e}")
        return False

# ============================================================
#  ICP PLUS  — vérification des créneaux
# ============================================================
SESSION_URL   = "https://icp.administracionespublicas.gob.es/icpplus/acInfo"
SLOTS_URL     = "https://icp.administracionespublicas.gob.es/icpplus/acCitar"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "Accept-Language": "es-ES,es;q=0.9,fr;q=0.8",
    "X-Requested-With": "XMLHttpRequest",
    "Referer": "https://icp.administracionespublicas.gob.es/icpplus/index.html",
}

def check_slots() -> bool:
    """Retourne True si des créneaux sont disponibles."""
    session = requests.Session()
    session.headers.update(HEADERS)

    try:
        # 1. Initialisation de session
        payload_info = {
            "provincia": PROVINCE_CODE,
            "tramite":   TRAMITE_CODE,
        }
        r1 = session.post(SESSION_URL, data=payload_info, timeout=15)
        r1.raise_for_status()
        log.debug(f"acInfo status: {r1.status_code}")

        # 2. Demande de créneaux
        payload_cita = {
            "provincia": PROVINCE_CODE,
            "tramite":   TRAMITE_CODE,
            "oficina":   "",          # toutes les officines
            "docType":   "dni",
            "docValue":  "",
            "nombre":    "",
            "linea":     "",
        }
        r2 = session.post(SLOTS_URL, data=payload_cita, timeout=15)
        r2.raise_for_status()

        content = r2.text.lower()
        log.debug(f"acCitar response (first 300): {content[:300]}")

        # Indicateurs négatifs (pas de RDV)
        negative_keywords = [
            "no hay citas",
            "no existen citas",
            "no quedan citas",
            "sin citas disponibles",
            "en este momento no hay",
        ]
        for kw in negative_keywords:
            if kw in content:
                log.info("Aucun créneau disponible.")
                return False

        # Si aucun indicateur négatif → potentiellement disponible
        log.info("Des créneaux semblent disponibles !")
        return True

    except requests.RequestException as e:
        log.error(f"Erreur réseau lors de la vérification : {e}")
        return False

# ============================================================
#  BOUCLE PRINCIPALE
# ============================================================
def main():
    log.info("=== Démarrage du bot RDV ICP Plus ===")
    send_telegram("🤖 <b>Bot RDV démarré !</b>\nJe surveille les créneaux à Alicante pour la prise d'empreintes (TIE).\nJe vous notifie dès qu'un RDV est disponible ✅")

    consecutive_errors = 0

    while True:
        try:
            log.info(f"Vérification en cours — {datetime.now().strftime('%H:%M:%S')}")
            available = check_slots()

            if available:
                msg = (
                    "🚨 <b>RDV DISPONIBLE !</b>\n\n"
                    "Des créneaux sont disponibles pour :\n"
                    "📍 <b>Alicante</b>\n"
                    "📋 Toma de huellas - TIE\n\n"
                    "👉 Rendez-vous vite sur :\n"
                    "https://sede.administracionespublicas.gob.es/pagina/index/directorio/icpplus\n\n"
                    "⏰ Faites vite, ils partent rapidement !"
                )
                send_telegram(msg)
                log.info("Notification envoyée ! Pause de 5 minutes avant la prochaine vérification.")
                time.sleep(300)   # pause 5 min après une alerte
            else:
                consecutive_errors = 0
                time.sleep(CHECK_INTERVAL)

        except KeyboardInterrupt:
            log.info("Arrêt du bot par l'utilisateur.")
            send_telegram("🛑 Bot RDV arrêté manuellement.")
            break
        except Exception as e:
            consecutive_errors += 1
            log.error(f"Erreur inattendue ({consecutive_errors}) : {e}")
            if consecutive_errors >= 5:
                send_telegram(f"⚠️ Bot RDV : {consecutive_errors} erreurs consécutives.\nErreur : {e}")
                consecutive_errors = 0
            time.sleep(CHECK_INTERVAL)

if __name__ == "__main__":
    main()
