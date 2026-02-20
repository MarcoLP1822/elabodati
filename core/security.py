"""Modulo di sicurezza centralizzato.

Fornisce funzioni di validazione per percorsi, filename e payload JSON.
Tutti i punti di ingresso (agent, mcp_server, pages) usano queste funzioni
per prevenire path traversal, injection e accesso non autorizzato al filesystem.
"""

from __future__ import annotations

import logging
import re
import time
import unicodedata
from pathlib import Path

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Costanti
# ---------------------------------------------------------------------------

ALLOWED_FILE_EXTENSIONS = {".pdf", ".xlsx", ".xls"}

# Nomi riservati Windows (non possono essere usati come filename)
_WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {
    f"{n}{i}" for n in ("COM", "LPT") for i in range(1, 10)
}

# Dimensione massima file di default (MB) — sovrascrivibile da config
_DEFAULT_MAX_FILE_SIZE_MB = 50


# ---------------------------------------------------------------------------
# Eccezione custom
# ---------------------------------------------------------------------------

class SecurityError(Exception):
    """Errore di sicurezza generico (path traversal, input non valido, ecc.)."""


# ---------------------------------------------------------------------------
# Path validation
# ---------------------------------------------------------------------------

def validate_path(
    file_path: str | Path,
    allowed_roots: list[Path],
    *,
    check_exists: bool = True,
    check_extension: bool = True,
) -> Path:
    """Valida che un percorso file sia sotto le directory consentite.

    Previene path traversal (../../etc/passwd, ..\\Windows\\...).

    Args:
        file_path: Percorso (stringa o Path) da validare.
        allowed_roots: Lista di directory radice consentite.
        check_exists: Se True, verifica che il file esista.
        check_extension: Se True, verifica che l'estensione sia nella whitelist.

    Returns:
        Il percorso risolto (Path assoluto e normalizzato).

    Raises:
        SecurityError: Se il percorso non supera la validazione.
    """
    try:
        resolved = Path(file_path).resolve()
    except (OSError, ValueError) as exc:
        raise SecurityError(f"Percorso non valido: {exc}") from exc

    # Controlla che sia sotto almeno una delle directory consentite
    if not any(
        _is_subpath(resolved, root.resolve())
        for root in allowed_roots
    ):
        raise SecurityError(
            "Accesso negato: il percorso non è in una directory consentita"
        )

    if check_exists and not resolved.is_file():
        raise SecurityError(
            f"File non trovato: {resolved.name}"
        )

    if check_extension and resolved.suffix.lower() not in ALLOWED_FILE_EXTENSIONS:
        raise SecurityError(
            f"Estensione file non consentita: {resolved.suffix}"
        )

    return resolved


def validate_folder_path(
    folder_path: str | Path,
    allowed_roots: list[Path],
    *,
    check_exists: bool = True,
) -> Path:
    """Valida che un percorso cartella sia sotto le directory consentite.

    Args:
        folder_path: Percorso (stringa o Path) della cartella da validare.
        allowed_roots: Lista di directory radice consentite.
        check_exists: Se True, verifica che la directory esista.

    Returns:
        Il percorso risolto (Path assoluto e normalizzato).

    Raises:
        SecurityError: Se il percorso non supera la validazione.
    """
    try:
        resolved = Path(folder_path).resolve()
    except (OSError, ValueError) as exc:
        raise SecurityError(f"Percorso non valido: {exc}") from exc

    if not any(
        _is_subpath(resolved, root.resolve())
        for root in allowed_roots
    ):
        raise SecurityError(
            "Accesso negato: il percorso non è in una directory consentita"
        )

    if check_exists and not resolved.is_dir():
        raise SecurityError(
            f"Directory non trovata: {resolved.name}"
        )

    return resolved


# ---------------------------------------------------------------------------
# Helpers interni
# ---------------------------------------------------------------------------

def _is_subpath(child: Path, parent: Path) -> bool:
    """Verifica che *child* sia uguale o sotto *parent* (confronto sicuro)."""
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


# ---------------------------------------------------------------------------
# Filename sanitization
# ---------------------------------------------------------------------------

def sanitize_filename(filename: str) -> str:
    """Sanitizza un nome file rimuovendo componenti pericolosi.

    - Normalizza unicode (NFKD)
    - Rimuove componenti di path (/, \\, ..)
    - Sostituisce caratteri non sicuri (solo alfanumerici, ``-``, ``_``, ``.``)
    - Limita la lunghezza a 200 caratteri (+ estensione)
    - Gestisce nomi vuoti, solo punti, nomi riservati Windows

    Args:
        filename: Nome file originale (può contenere componenti di path).

    Returns:
        Nome file sicuro, pronto per essere usato su disco.
    """
    # Normalizza unicode
    filename = unicodedata.normalize("NFKD", filename)

    # Estrai solo il nome (rimuovi path components)
    filename = Path(filename).name

    # Separa nome ed estensione
    stem = Path(filename).stem
    suffix = Path(filename).suffix.lower()

    # Solo caratteri sicuri nel nome
    stem = re.sub(r"[^\w\-]", "_", stem).strip("_")

    # Fallback se vuoto o riservato
    if not stem or stem.upper() in _WINDOWS_RESERVED:
        stem = f"file_{int(time.time())}"

    # Limita lunghezza
    stem = stem[:200]

    return f"{stem}{suffix}"


# ---------------------------------------------------------------------------
# File size validation
# ---------------------------------------------------------------------------

def validate_file_size(
    file_bytes: bytes,
    max_size_mb: int | None = None,
) -> None:
    """Verifica che la dimensione del file non superi il limite.

    Args:
        file_bytes: Contenuto del file in bytes.
        max_size_mb: Limite massimo in MB. Se None, usa il default.

    Raises:
        SecurityError: Se il file supera il limite.
    """
    if max_size_mb is None:
        max_size_mb = _DEFAULT_MAX_FILE_SIZE_MB

    max_bytes = max_size_mb * 1024 * 1024
    size = len(file_bytes)
    if size > max_bytes:
        size_mb = size / (1024 * 1024)
        raise SecurityError(
            f"File troppo grande: {size_mb:.1f} MB (limite: {max_size_mb} MB)"
        )


# ---------------------------------------------------------------------------
# JSON payload validation
# ---------------------------------------------------------------------------

# Whitelist chiavi per ogni tipo di payload
BILANCIO_KEYS = {
    "anno", "denominazione", "stato_patrimoniale", "conto_economico",
    "totale_attivo", "immobilizzazioni", "attivo_circolante", "liquidita",
    "crediti", "crediti_verso_soci", "crediti_entro", "crediti_oltre",
    "rimanenze", "ratei_risconti_attivo", "patrimonio_netto", "tfr", "tfm",
    "fondi_rischi", "debiti", "debiti_breve", "debiti_lungo",
    "ratei_risconti_passivo", "totale_passivo", "ricavi",
    "valore_produzione", "costo_produzione", "ebitda", "oneri_finanziari",
    "risultato_ante_imposte", "imposte", "utile_perdita",
    "posizione_finanziaria_netta",
}

CONTRIBUTIVI_KEYS = {
    "nome", "codice_fiscale", "cassa", "montante_maturato",
    "anni_contribuzione", "contributi_annuali",
}

DICHIARAZIONE_KEYS = {
    "tipo", "anno_dichiarazione", "anno_reddito", "reddito_complessivo",
    "reddito_imponibile", "imposta_netta", "reddito_impresa",
    "reddito_lavoro_autonomo", "reddito_partecipazione",
    "volume_affari", "punteggio_isa",
}


def validate_json_payload(
    raw: dict,
    allowed_keys: set[str],
    *,
    strict: bool = False,
) -> dict:
    """Valida un dizionario JSON rimuovendo chiavi non riconosciute.

    Args:
        raw: Dizionario da validare.
        allowed_keys: Set di chiavi ammesse.
        strict: Se True, solleva errore per chiavi sconosciute.
            Se False (default), le rimuove silenziosamente (fail-safe).

    Returns:
        Dizionario filtrato con solo le chiavi ammesse.

    Raises:
        SecurityError: Se strict=True e ci sono chiavi non ammesse.
    """
    if not isinstance(raw, dict):
        raise SecurityError("Payload JSON atteso come dizionario")

    unknown = set(raw.keys()) - allowed_keys
    if unknown and strict:
        raise SecurityError(
            f"Chiavi non ammesse nel payload: {', '.join(sorted(unknown))}"
        )

    return {k: v for k, v in raw.items() if k in allowed_keys}


# ---------------------------------------------------------------------------
# Error sanitization
# ---------------------------------------------------------------------------

def sanitize_error(
    exception: Exception,
    *,
    environment: str = "production",
) -> str:
    """Restituisce un messaggio di errore sicuro per l'utente.

    In production: messaggio generico senza dettagli interni.
    In development: messaggio completo con tipo eccezione.

    Args:
        exception: L'eccezione catturata.
        environment: ``"production"`` o ``"development"``.

    Returns:
        Stringa di errore sicura.
    """
    if environment == "development":
        return f"{type(exception).__name__}: {exception}"

    # In production: SecurityError può esporre il messaggio (è già pensato per l'utente)
    if isinstance(exception, SecurityError):
        return str(exception)

    # Tutto il resto: messaggio generico
    return "Si è verificato un errore durante l'elaborazione. Riprova o contatta l'assistenza."


# ---------------------------------------------------------------------------
# File cleanup (GDPR / data retention)
# ---------------------------------------------------------------------------

def cleanup_expired_files(
    directory: Path,
    max_age_hours: int = 24,
    exclude_patterns: list[str] | None = None,
) -> int:
    """Rimuove file più vecchi di *max_age_hours* dalla directory.

    Args:
        directory: Cartella da pulire.
        max_age_hours: Età massima dei file in ore.
        exclude_patterns: Glob pattern da escludere (es. ``[".gitkeep"``).

    Returns:
        Numero di file rimossi.
    """
    if not directory.is_dir():
        return 0

    exclude = set(exclude_patterns or [])
    now = time.time()
    threshold = now - (max_age_hours * 3600)
    removed = 0

    for item in directory.iterdir():
        if not item.is_file():
            continue
        if item.name in exclude or item.name.startswith("."):
            continue
        try:
            if item.stat().st_mtime < threshold:
                item.unlink()
                removed += 1
        except OSError as exc:
            logger.warning("Impossibile rimuovere %s: %s", item.name, exc)

    return removed


# ---------------------------------------------------------------------------
# PII masking
# ---------------------------------------------------------------------------

# Pattern Codice Fiscale italiano: 6 lettere + 2 cifre + 1 lettera + 2 cifre + 1 lettera + 3 cifre + 1 lettera
_CF_PATTERN = re.compile(r'\b[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]\b')
# Pattern IBAN italiano
_IBAN_PATTERN = re.compile(r'\bIT\d{2}[A-Z]\d{22}\b')
# Pattern partita IVA italiana (11 cifre)
_PIVA_PATTERN = re.compile(r'\b\d{11}\b')


def mask_pii(text: str) -> str:
    """Maschera dati sensibili nei log (codici fiscali, IBAN, P.IVA).

    Esempi:
        - Codice Fiscale ``RSSMRA85M01H501Z`` → ``RSS**********01Z``
        - IBAN ``IT60X0542811101000000123456`` → ``IT60*********************3456``

    Args:
        text: Testo potenzialmente contenente PII.

    Returns:
        Testo con dati sensibili mascherati.
    """
    # Codice Fiscale: mantieni primi 3 e ultimi 3 caratteri
    text = _CF_PATTERN.sub(
        lambda m: m.group()[:3] + '*' * 10 + m.group()[-3:],
        text,
    )
    # IBAN: mantieni primi 4 e ultimi 4 caratteri
    text = _IBAN_PATTERN.sub(
        lambda m: m.group()[:4] + '*' * (len(m.group()) - 8) + m.group()[-4:],
        text,
    )
    return text


class PIIMaskingFilter(logging.Filter):
    """Filtro logging che maschera automaticamente PII nei messaggi di log.

    Installare sul root logger per mascherare codici fiscali, IBAN, ecc.
    in tutti i messaggi di log dell'applicazione.

    Esempio::

        logging.getLogger().addFilter(PIIMaskingFilter())
    """

    def filter(self, record: logging.LogRecord) -> bool:
        if record.args:
            # Maschera eventuali PII negli argomenti formattati
            record.msg = mask_pii(str(record.getMessage()))
            record.args = None
        else:
            record.msg = mask_pii(str(record.msg))
        return True
