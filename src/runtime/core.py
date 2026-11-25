from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from typing import Any
from datetime import datetime
from pathlib import Path

IS_FROZEN = bool(getattr(sys, "frozen", False))
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
APP_DIR = (
    Path(sys.executable).resolve().parent
    if IS_FROZEN
    else Path(__file__).resolve().parents[2]
)

SCRIPT_DIR = APP_DIR
RECORDER_SCRIPT = RESOURCE_DIR / "src" / "runtime" / "dl_cb.py"
ROOM_URL_RE = re.compile(r"^https?://(www\.)?chaturbate\.com/[^/]+/?$")
STRIPCHAT_ROOM_URL_RE = re.compile(
    r"^https?://(?:[a-z0-9-]+\.)?stripchat\.(?:com|org|net)/[^/?#]+/?$",
    re.IGNORECASE,
)
XHAMSTER_LIVE_ROOM_URL_RE = re.compile(
    r"^https?://(?:[a-z0-9-]+\.)?xhamsterlive\.com/(?:room/)?[^/?#]+/?$",
    re.IGNORECASE,
)
RUNTIME_LOG_MAX_BYTES = 1024 * 1024
RUNTIME_LOG_MAX_BACKUPS = 2
RUNTIME_RUN_ID = uuid.uuid4().hex[:12]


def is_live_room_url(url: str) -> bool:
    """Prüft, ob die angegebene URL zu einer unterstützten Cam-Plattform (Chaturbate, Stripchat, xHamsterLive) gehört.

    Input:
        url (str): Zu prüfende Raum-URL.

    Was passiert:
        1. Prüfung / Validierung: Gleicht die URL gegen reguläre Ausdrücke für unterstützte Plattformen ab.
        2. Kernverarbeitung / Logik / Seiteneffekte: Überprüft ROOM_URL_RE, STRIPCHAT_ROOM_URL_RE und XHAMSTER_LIVE_ROOM_URL_RE.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert True bei Match, sonst False.

    Output:
        bool: True, wenn es sich um eine unterstützte Live-Room-URL handelt, andernfalls False.
    """
    return bool(
        ROOM_URL_RE.match(url)
        or STRIPCHAT_ROOM_URL_RE.match(url)
        or XHAMSTER_LIVE_ROOM_URL_RE.match(url)
    )


def is_frozen_app() -> bool:
    """Gibt an, ob die Anwendung als kompilierte PyInstaller-Binary ausgeführt wird.

    Input:
        Keine.

    Was passiert:
        1. Prüfung / Validierung: Liest das globale Flag IS_FROZEN aus.
        2. Kernverarbeitung / Logik / Seiteneffekte: Überprüft sys.frozen.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert den booleschen Zustand zurück.

    Output:
        bool: True bei PyInstaller-Umgebung, False im normalen Python-Interpreter.
    """
    return IS_FROZEN


def resource_path(*parts: str) -> Path:
    """Ermittelt den absoluten Dateipfad zu einer internen Ressource (PyInstaller _MEIPASS oder Repository).

    Input:
        *parts (str): Teilpfad-Komponenten relativ zum Ressourcenverzeichnis.

    Was passiert:
        1. Prüfung / Validierung: Nimmt Pfadkomponenten entgegen.
        2. Kernverarbeitung / Logik / Seiteneffekte: Verbindet RESOURCE_DIR mit den übergebenen Teilpfaden.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt das aufgelöste Path-Objekt zurück.

    Output:
        Path: Absoluter Pfad zur angeforderten Ressource.
    """
    return RESOURCE_DIR.joinpath(*parts)


def app_path(*parts: str) -> Path:
    """Ermittelt den absoluten Dateipfad relativ zum Anwendungs- bzw. Installationsverzeichnis.

    Input:
        *parts (str): Teilpfad-Komponenten relativ zum Anwendungsverzeichnis.

    Was passiert:
        1. Prüfung / Validierung: Nimmt Pfadkomponenten entgegen.
        2. Kernverarbeitung / Logik / Seiteneffekte: Verbindet APP_DIR mit den übergebenen Komponenten.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt das Path-Objekt zurück.

    Output:
        Path: Absoluter Pfad im Anwendungsverzeichnis.
    """
    return APP_DIR.joinpath(*parts)


def runtime_log_path(name: str) -> Path:
    """Liefert den normalisierten Dateipfad für ein benanntes Runtime-Log.

    Input:
        name (str): Name des Logfiles (z. B. 'downloads' oder 'app_flow').

    Was passiert:
        1. Prüfung / Validierung: Bereinigt Sonderzeichen im Namen zu Unterstrichen und setzt bei leerem Namen auf 'app_flow'.
        2. Kernverarbeitung / Logik / Seiteneffekte: Nutzt PLAYERGRID_LOG_DIR, falls gesetzt, andernfalls logs/.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Erzeugt den Dateipfad mit .log-Erweiterung.

    Output:
        Path: Absoluter Dateipfad der Logdatei.
    """
    safe_name = "".join(
        char if char.isalnum() or char in {"-", "_"} else "_"
        for char in str(name or "").strip()
    )
    safe_name = safe_name.strip("._") or "app_flow"
    configured_log_dir = os.environ.get("PLAYERGRID_LOG_DIR", "").strip()
    logs_dir = (
        Path(configured_log_dir).expanduser()
        if configured_log_dir
        else app_path("logs")
    )
    logs_dir.mkdir(parents=True, exist_ok=True)
    return logs_dir / f"{safe_name}.log"


def append_runtime_log(name: str, event: str, **fields: object) -> Path | None:
    """Hängt einen strukturierten JSON-Logeintrag mit Zeitstempel und PID an ein benanntes Runtime-Log an.

    Input:
        name (str): Name der Ziel-Logdatei (ohne Dateiendung).
        event (str): Bezeichnung des Ereignisses.
        **fields (object): Beliebige zusätzliche Schlüssel-Wert-Paare für den JSON-Eintrag.

    Was passiert:
        1. Prüfung / Validierung: Ermittelt den Logpfad via runtime_log_path() und erstellt Basis-Payload (Zeitstempel, PID, Event).
        2. Kernverarbeitung / Logik / Seiteneffekte: Serialisiert den Eintrag als JSON-Zeile und hängt ihn an die Datei an.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt den Pfad der Logdatei zurück oder fängt OSError ab und liefert None.

    Output:
        Path | None: Pfad der geschriebenen Logdatei oder None bei Schreibfehlern.
    """
    path = runtime_log_path(name)
    # Pytest executes production code in-process and otherwise contaminates
    # the same diagnostic files used for real desktop runs.  Keep test output
    # separate whenever the normal runtime_log_path implementation is active;
    # tests that deliberately replace the path continue to exercise rotation
    # against their explicit temporary file.
    if (
        os.environ.get("PYTEST_CURRENT_TEST")
        and not os.environ.get("PLAYERGRID_LOG_DIR", "").strip()
        and getattr(runtime_log_path, "__module__", __name__) == __name__
    ):
        test_dir = app_path("logs", "tests")
        test_dir.mkdir(parents=True, exist_ok=True)
        safe_name = "".join(
            char if char.isalnum() or char in {"-", "_"} else "_"
            for char in str(name or "").strip()
        ).strip("._") or "app_flow"
        path = test_dir / f"{safe_name}_{os.getpid()}.log"
    payload = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "pid": os.getpid(),
        "run_id": RUNTIME_RUN_ID,
        "event": str(event or "").strip() or "event",
    }
    payload.update(fields)
    try:
        rotate_log_file(
            path,
            max_bytes=RUNTIME_LOG_MAX_BYTES,
            max_backups=RUNTIME_LOG_MAX_BACKUPS,
        )
        with path.open("a", encoding="utf-8") as handle:
            handle.write(
                json.dumps(payload, ensure_ascii=True, default=str, sort_keys=True)
                + "\n"
            )
    except OSError as exc:
        print(f"[runtime-log] {path}: {exc}", file=sys.stderr)
        return None
    return path


def _tool_names(name: str) -> list[str]:
    """Generiert plattformspezifische Dateinamen für ausführbare Programme (z. B. .exe auf Windows).

    Input:
        name (str): Basisname des Programms (z. B. 'ffmpeg').

    Was passiert:
        1. Prüfung / Validierung: Prüft das Betriebssystem über sys.platform.
        2. Kernverarbeitung / Logik / Seiteneffekte: Ergänzt unter Windows '.exe', falls noch nicht vorhanden.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert die Liste möglicher Dateinamen.

    Output:
        list[str]: Liste der zu suchenden Binärdateinamen.
    """
    if sys.platform.startswith("win") and not name.lower().endswith(".exe"):
        return [f"{name}.exe", name]
    return [name]


def find_bundled_tool(name: str) -> Path | None:
    """Sucht nach einer mitgelieferten Binärdatei im Anwendungs- oder Ressourcenverzeichnis.

    Input:
        name (str): Name des Tools (z. B. 'ffmpeg', 'streamlink').

    Was passiert:
        1. Prüfung / Validierung: Ermittelt die Kandidatennamen über _tool_names(name).
        2. Kernverarbeitung / Logik / Seiteneffekte: Prüft die Existenz in APP_DIR und RESOURCE_DIR.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt den ersten gefundenen Pfad aufgelöst zurück oder None.

    Output:
        Path | None: Absoluter Pfad zum gefundenen Tool oder None.
    """
    for base_dir in (APP_DIR, RESOURCE_DIR):
        for candidate_name in _tool_names(name):
            candidate = base_dir / candidate_name
            if candidate.exists():
                return candidate.resolve()
    return None


def is_command_available(name: str) -> bool:
    """Prüft, ob ein Befehl entweder als mitgelieferte Binärdatei oder im System-PATH verfügbar ist.

    Input:
        name (str): Name des auszuführenden Programms.

    Was passiert:
        1. Prüfung / Validierung: Sucht zuerst mit find_bundled_tool().
        2. Kernverarbeitung / Logik / Seiteneffekte: Falls nicht mitgeliefert, wird shutil.which() im System-PATH aufgerufen.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt True zurück bei Verfügbarkeit, sonst False.

    Output:
        bool: True, wenn der Befehl ausführbar ist, andernfalls False.
    """
    return find_bundled_tool(name) is not None or shutil.which(name) is not None


def resolve_command(name: str) -> str:
    """Löst den vollständigen Pfad eines externen Tools auf (bevorzugt mitgelieferte Bundles).

    Input:
        name (str): Name des externen Tools.

    Was passiert:
        1. Prüfung / Validierung: Sucht nach lokal gebündelten Binärdateien.
        2. Kernverarbeitung / Logik / Seiteneffekte: Nutzt shutil.which() als Fallback für Systempfade.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt den Pfad oder den ursprünglichen Namen als String zurück.

    Output:
        str: Aufgelöster Programmpfad oder Originalname als Fallback.
    """
    bundled = find_bundled_tool(name)
    if bundled is not None:
        return str(bundled)
    return shutil.which(name) or name


def build_main_entry_command(*args: str) -> list[str]:
    """Erstellt den Befehlsaufruf zum Starten eines neuen Hauptprozesses (Binary oder Python-Modul).

    Input:
        *args (str): Zusätzliche CLI-Argumente für den Subprozess.

    Was passiert:
        1. Prüfung / Validierung: Prüft, ob die Anwendung gefroren ist (IS_FROZEN).
        2. Kernverarbeitung / Logik / Seiteneffekte: Bei Binary wird sys.executable direkt verwendet, sonst sys.executable mit '-m', 'src.player'.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Hängt die übergebenen Argumente an die Liste an.

    Output:
        list[str]: Vollständige Befehlsliste für subprocess.Popen.
    """
    if IS_FROZEN:
        return [str(Path(sys.executable).resolve()), *args]
    # Use module entry point (-m src.player) which loads __main__.py for CLI argument processing
    return [sys.executable, "-m", "src.player", *args]


def check_free_disk_space(target_path: Path | str, min_gb: float = 1.0) -> tuple[bool, float]:
    """Prüft den verbleibenden freien Festplattenspeicherplatz auf dem Ziellaufwerk.

    Input:
        target_path (Path | str): Pfad zum Zielverzeichnis oder einer Datei darauf.
        min_gb (float): Erforderlicher Mindestspeicherplatz in Gigabyte (Standard: 1.0).

    Was passiert:
        1. Prüfung / Validierung: Löst den Pfad auf und wandert zum nächsten existierenden Elternverzeichnis zurück.
        2. Kernverarbeitung / Logik / Seiteneffekte: Ruft shutil.disk_usage() auf und rechnet freie Bytes in Gigabyte um.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Vergleicht den Wert mit min_gb; bei Fehlern wird optimistisch (True, 999.0) zurückgegeben.

    Output:
        tuple[bool, float]: Tupel aus (Speicher ausreichend, freier Speicher in GB).
    """
    try:
        path = Path(target_path).expanduser().resolve()
        while not path.exists() and path.parent != path:
            path = path.parent
        usage = shutil.disk_usage(str(path))
        free_gb = usage.free / (1024 ** 3)
        return (free_gb >= min_gb, free_gb)
    except Exception:
        return (True, 999.0)


def rotate_log_file(log_path: Path, max_bytes: int = 10 * 1024 * 1024, max_backups: int = 3) -> None:
    """Rotiert Log-Dateien, wenn sie die maximale Größe überschreiten.

    Input:
        log_path (Path): Pfad zur Logdatei.
        max_bytes (int): Maximale Dateigröße in Bytes vor Rotation (Standard: 10 MB).
        max_backups (int): Maximale Anzahl an Backup-Dateien (Standard: 3).

    Was passiert:
        1. Prüfung / Validierung: Prüft Existenz und Größe der Logdatei; bricht ab, wenn Schwellenwert nicht erreicht ist.
        2. Kernverarbeitung / Logik / Seiteneffekte: Verschiebt bestehende Backups (.1, .2 ...) um eine Stufe nach oben und benennt die aktuelle Datei in .1 um.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Fängt OSError stillschweigend ab.

    Output:
        None.
    """
    try:
        if not log_path.exists() or log_path.stat().st_size < max_bytes:
            return
        for i in range(max_backups - 1, 0, -1):
            s = log_path.with_name(f"{log_path.name}.{i}")
            d = log_path.with_name(f"{log_path.name}.{i + 1}")
            if s.exists():
                if d.exists():
                    d.unlink()
                s.rename(d)
        first_backup = log_path.with_name(f"{log_path.name}.1")
        if first_backup.exists():
            first_backup.unlink()
        log_path.rename(first_backup)
    except OSError:
        pass



_KILL_ON_CLOSE_JOB_HANDLE: int | None = None


def _get_kill_on_close_job() -> int | None:
    """Erzeugt oder liefert das Windows Job Object mit KILL_ON_JOB_CLOSE für Kindprozesse.

    Input:
        Keine.

    Was passiert:
        1. Prüfung / Validierung: Prüft sys.platform auf 'win32' und liest den Cache _KILL_ON_CLOSE_JOB_HANDLE.
        2. Kernverarbeitung / Logik / Seiteneffekte: Ruft Windows-APIs (CreateJobObjectW, SetInformationJobObject mit JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE) via ctypes auf.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Cached das Job-Handle oder speichert 0 bei Fehlern; gibt das Handle als Integer zurück oder None.

    Output:
        int | None: Windows Job-Object-Handle oder None auf Nicht-Windows-Systemen/Fehlern.
    """
    global _KILL_ON_CLOSE_JOB_HANDLE
    if sys.platform != "win32":
        return None
    if _KILL_ON_CLOSE_JOB_HANDLE is not None:
        return _KILL_ON_CLOSE_JOB_HANDLE or None
    try:
        import ctypes
        from ctypes import wintypes

        class _BasicLimits(ctypes.Structure):
            """Ctypes-Struktur für JOBOBJECT_BASIC_LIMIT_INFORMATION der Windows-API.

            Attribute:
                PerProcessUserTimeLimit (c_int64): Maximales CPU-Zeitlimit pro Prozess.
                PerJobUserTimeLimit (c_int64): Maximales CPU-Zeitlimit für den gesamten Job.
                LimitFlags (DWORD): Flags zur Festlegung der aktiven Begrenzungen.
                MinimumWorkingSetSize (c_size_t): Minimale Working-Set-Größe.
                MaximumWorkingSetSize (c_size_t): Maximale Working-Set-Größe.
                ActiveProcessLimit (DWORD): Maximale Anzahl aktiver Prozesse im Job.
                Affinity (c_size_t): Prozessor-Affinitätsmaske.
                PriorityClass (DWORD): Prioritätsklasse für Prozesse im Job.
                SchedulingClass (DWORD): Scheduling-Klasse für Prozesse im Job.
            """
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_int64),
                ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD),
            ]

        class _IoCounters(ctypes.Structure):
            """Ctypes-Struktur für IO_COUNTERS der Windows-API.

            Attribute:
                ReadOperationCount (c_uint64): Anzahl durchgeführter Leseoperationen.
                WriteOperationCount (c_uint64): Anzahl durchgeführter Schreiboperationen.
                OtherOperationCount (c_uint64): Anzahl sonstiger I/O-Operationen.
                ReadTransferCount (c_uint64): Anzahl gelesener Bytes.
                WriteTransferCount (c_uint64): Anzahl geschriebener Bytes.
                OtherTransferCount (c_uint64): Anzahl übertragener Bytes sonstiger Operationen.
            """
            _fields_ = [(n, ctypes.c_uint64) for n in (
                "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

        class _ExtendedLimits(ctypes.Structure):
            """Ctypes-Struktur für JOBOBJECT_EXTENDED_LIMIT_INFORMATION der Windows-API.

            Attribute:
                BasicLimitInformation (_BasicLimits): Basis-Limitkonfiguration des Job-Objekts.
                IoInfo (_IoCounters): I/O-Statistiken und Zähler.
                ProcessMemoryLimit (c_size_t): Maximaler Arbeitsspeicher pro Einzelprozess.
                JobMemoryLimit (c_size_t): Maximaler Arbeitsspeicher für den gesamten Job.
                PeakProcessMemoryUsed (c_size_t): Spitzen-Speichernutzung eines Prozesses.
                PeakJobMemoryUsed (c_size_t): Spitzen-Speichernutzung des gesamten Jobs.
            """
            _fields_ = [
                ("BasicLimitInformation", _BasicLimits),
                ("IoInfo", _IoCounters),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateJobObjectW.restype = wintypes.HANDLE
        kernel32.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
        kernel32.SetInformationJobObject.argtypes = [
            wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD,
        ]
        handle = kernel32.CreateJobObjectW(None, None)
        if not handle:
            _KILL_ON_CLOSE_JOB_HANDLE = 0
            return None
        info = _ExtendedLimits()
        info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        ok = kernel32.SetInformationJobObject(
            handle, 9, ctypes.byref(info), ctypes.sizeof(info)  # JobObjectExtendedLimitInformation
        )
        if not ok:
            kernel32.CloseHandle(handle)
            _KILL_ON_CLOSE_JOB_HANDLE = 0
            return None
        _KILL_ON_CLOSE_JOB_HANDLE = int(handle)
        return _KILL_ON_CLOSE_JOB_HANDLE
    except Exception:
        _KILL_ON_CLOSE_JOB_HANDLE = 0
        return None


def assign_process_to_kill_job(proc: object) -> bool:
    """Bindet einen Subprozess an das Windows Kill-on-Close Job Object (verhindert Zombies).

    Input:
        proc (object): Subprozess-Instanz mit pid-Attribut (z. B. subprocess.Popen).

    Was passiert:
        1. Prüfung / Validierung: Prüft Windows-Plattform und ruft _get_kill_on_close_job() auf.
        2. Kernverarbeitung / Logik / Seiteneffekte: Öffnet den Prozess via OpenProcess (PROCESS_SET_QUOTA | PROCESS_TERMINATE) und weist ihn AssignProcessToJobObject zu.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Schließt das Prozess-Handle im finally-Block und liefert True bei Erfolg, sonst False.

    Output:
        bool: True bei erfolgreicher Zuweisung, andernfalls False.
    """
    if sys.platform != "win32":
        return False
    handle = _get_kill_on_close_job()
    if not handle:
        return False
    try:
        import ctypes
        from ctypes import wintypes

        pid = getattr(proc, "pid", None)
        if not pid:
            return False
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        # PROCESS_SET_QUOTA | PROCESS_TERMINATE
        proc_handle = kernel32.OpenProcess(0x0100 | 0x0001, False, int(pid))
        if not proc_handle:
            return False
        try:
            return bool(kernel32.AssignProcessToJobObject(handle, proc_handle))
        finally:
            kernel32.CloseHandle(proc_handle)
    except Exception:
        return False


def spawn_supervised_process(command: Any, **kwargs: Any) -> subprocess.Popen:
    """Startet einen Subprozess asynchron und bindet ihn an das Windows Job Object zur automatischen Bereinigung.

    Input:
        command (Any): Auszuführender Befehl als Liste oder String.
        **kwargs (Any): Zusätzliche Parameter für subprocess.Popen.

    Was passiert:
        1. Prüfung / Validierung: Startet den Kindprozess über subprocess.Popen(command, **kwargs).
        2. Kernverarbeitung / Logik / Seiteneffekte: Bindet den Prozess über assign_process_to_kill_job() an das Windows-Job-Object.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Protokolliert eventuelle Zuweisungsfehler im System-Resilience-Log und liefert die Popen-Instanz zurück.

    Output:
        subprocess.Popen: Die gestartete Subprozess-Instanz.
    """
    proc = subprocess.Popen(command, **kwargs)
    try:
        assigned = assign_process_to_kill_job(proc)
        if not assigned and sys.platform.startswith("win") and proc.poll() is None:
            append_runtime_log(
                "system_resilience",
                "spawn_supervised_process_assign_failed",
                pid=getattr(proc, "pid", None),
                error="assign_process_to_kill_job returned False",
            )
    except Exception as exc:
        append_runtime_log(
            "system_resilience",
            "spawn_supervised_process_assign_failed",
            pid=getattr(proc, "pid", None),
            error=str(exc),
        )
    return proc


def run_supervised_process(
    command: Any,
    *,
    input: Any = None,
    timeout: float | None = None,
    check: bool = False,
    capture_output: bool = False,
    text: bool | None = None,
    **kwargs: Any,
) -> subprocess.CompletedProcess:
    """Führt einen Subprozess synchron aus, überwacht dessen Lebenszyklus und fängt Timeouts ab.

    Input:
        command (Any): Auszuführender Befehl.
        input (Any): Optionale Eingabedaten für stdin.
        timeout (float | None): Maximales Zeitlimit in Sekunden.
        check (bool): Ob bei Exitcode != 0 eine CalledProcessError ausgelöst werden soll.
        capture_output (bool): Ob stdout und stderr abgefangen werden sollen.
        text (bool | None): Ob Streams als Strings dekodiert werden sollen.
        **kwargs (Any): Weitere Parameter für Popen.

    Was passiert:
        1. Prüfung / Validierung: Validiert Argument-Kombinationen (z. B. input/stdin, capture_output/stdout).
        2. Kernverarbeitung / Logik / Seiteneffekte: Startet den Prozess via spawn_supervised_process und kommuniziert über proc.communicate(input, timeout).
        3. Abschluss / Rückgabe / Fehlerbehandlung: Bei Timeout oder Ausnahmen wird der Prozess beendet (kill & wait); bei check=True und Fehlercode wird CalledProcessError ausgelöst; liefert CompletedProcess.

    Output:
        subprocess.CompletedProcess: Ergebnisobjekt mit Rückgabecode, stdout und stderr.
    """
    if input is not None:
        if kwargs.get("stdin") is not None:
            raise ValueError("stdin and input arguments may not be used together.")
        kwargs["stdin"] = subprocess.PIPE

    if capture_output:
        if kwargs.get("stdout") is not None or kwargs.get("stderr") is not None:
            raise ValueError(
                "stdout and stderr arguments may not be used with capture_output."
            )
        kwargs["stdout"] = subprocess.PIPE
        kwargs["stderr"] = subprocess.PIPE

    proc = spawn_supervised_process(command, text=text, **kwargs)
    try:
        stdout, stderr = proc.communicate(input=input, timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            proc.kill()
        except OSError:
            pass
        try:
            proc.wait()
        except OSError:
            pass
        raise
    except Exception:
        try:
            proc.kill()
        except OSError:
            pass
        try:
            proc.wait()
        except OSError:
            pass
        raise
    retcode = proc.poll()
    if retcode is None:
        retcode = proc.returncode or 0
    if check and retcode:
        raise subprocess.CalledProcessError(
            retcode, proc.args, output=stdout, stderr=stderr
        )
    return subprocess.CompletedProcess(proc.args, retcode, stdout, stderr)
