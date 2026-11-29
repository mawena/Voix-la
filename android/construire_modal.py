"""Construit l'APK Android de Voix-là sur Modal (processeur seul), sans signature.

    ~/.local/opt/modal/bin/python3 android/construire_modal.py

- image Debian avec JDK 21 (cible JVM 17) et le SDK Android (cmdline-tools, platforms;android-36,
  build-tools;36.0.0) mis en cache dans l'image ;
- volume Modal « voixla-gradle » pour le cache Gradle (~/.gradle : wrapper, dépendances) ;
- envoi du dossier android/ (sans build/, .gradle/, sortie/), ./gradlew assembleRelease ;
- l'APK non signé revient dans android/sortie/voix-la-<version>-non-signe.apk.

La signature se fait ensuite sur le VPS (zipalign + apksigner), jamais sur Modal.
Au premier passage, la police du site (woff2) est convertie en TTF pour res/font/.
"""

from __future__ import annotations

import io
import re
import sys
import tarfile
from pathlib import Path

import modal

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent
POLICE_WOFF2 = RACINE / "web" / "voixla_web" / "statique" / "bricolage-grotesque.woff2"
POLICE_TTF = ICI / "app" / "src" / "main" / "res" / "font" / "bricolage.ttf"
EXCLUS = {"build", ".gradle", "sortie", ".kotlin", ".idea", "local.properties"}

SDK = "/opt/android-sdk"
OUTILS = "https://dl.google.com/android/repository/commandlinetools-linux-13114758_latest.zip"

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("openjdk-21-jdk-headless", "unzip", "wget", "ca-certificates")
    .run_commands(
        f"mkdir -p {SDK}/cmdline-tools",
        f"wget -q {OUTILS} -O /tmp/outils.zip",
        f"unzip -q /tmp/outils.zip -d {SDK}/cmdline-tools && mv {SDK}/cmdline-tools/cmdline-tools {SDK}/cmdline-tools/latest",
        f"yes | {SDK}/cmdline-tools/latest/bin/sdkmanager --sdk_root={SDK} --licenses > /dev/null",
        f"{SDK}/cmdline-tools/latest/bin/sdkmanager --sdk_root={SDK} 'platform-tools' 'platforms;android-36' 'build-tools;36.0.0' > /dev/null",
        "rm -f /tmp/outils.zip",
    )
    .pip_install("fonttools", "brotli")
    .env({"ANDROID_HOME": SDK, "ANDROID_SDK_ROOT": SDK, "JAVA_HOME": "/usr/lib/jvm/java-21-openjdk-amd64"})
)

cache_gradle = modal.Volume.from_name("voixla-gradle", create_if_missing=True)
app = modal.App("voixla-android")


@app.function(image=image, cpu=8, memory=16384, timeout=3600, volumes={"/root/.gradle": cache_gradle})
def construire(archive: bytes) -> dict:
    """Décompresse le projet, lance assembleRelease, renvoie l'APK (ou la fin du journal)."""
    import subprocess

    travail = Path("/tmp/android")
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(travail, filter="data")
    (travail / "local.properties").write_text(f"sdk.dir={SDK}\n")
    (travail / "gradlew").chmod(0o755)
    proc = subprocess.run(
        ["./gradlew", "--no-daemon", "--stacktrace", "assembleRelease"],
        cwd=travail, capture_output=True, text=True,
    )
    journal = proc.stdout + "\n" + proc.stderr
    cache_gradle.commit()
    apks = list((travail / "app" / "build" / "outputs" / "apk" / "release").glob("*.apk"))
    resultat = {"code": proc.returncode, "journal": journal[-60000:]}
    if proc.returncode == 0 and apks:
        resultat["apk"] = apks[0].read_bytes()
        mapping = travail / "app" / "build" / "outputs" / "mapping" / "release" / "mapping.txt"
        if mapping.exists():
            resultat["mapping"] = mapping.read_bytes()
    return resultat


@app.function(image=image, timeout=300)
def convertir_police(woff2: bytes) -> bytes:
    """woff2 (police variable du site) -> TTF lisible par Android (res/font)."""
    from fontTools.ttLib import TTFont

    police = TTFont(io.BytesIO(woff2))
    police.flavor = None
    sortie = io.BytesIO()
    police.save(sortie)
    return sortie.getvalue()


def archiver() -> bytes:
    """Archive tar.gz du dossier android/, sans les produits de construction."""
    tampon = io.BytesIO()
    with tarfile.open(fileobj=tampon, mode="w:gz") as tar:
        for chemin in sorted(ICI.rglob("*")):
            relatif = chemin.relative_to(ICI)
            if any(partie in EXCLUS for partie in relatif.parts) or chemin.is_dir():
                continue
            tar.add(chemin, arcname=str(relatif))
    return tampon.getvalue()


def version() -> str:
    texte = (ICI / "app" / "build.gradle.kts").read_text()
    return re.search(r'versionName\s*=\s*"([^"]+)"', texte).group(1)


def principal() -> int:
    sortie = ICI / "sortie"
    sortie.mkdir(exist_ok=True)
    with modal.enable_output(), app.run():
        if not POLICE_TTF.exists() and POLICE_WOFF2.exists():
            print("Conversion de la police du site…", flush=True)
            POLICE_TTF.parent.mkdir(parents=True, exist_ok=True)
            POLICE_TTF.write_bytes(convertir_police.remote(POLICE_WOFF2.read_bytes()))
        archive = archiver()
        print(f"Envoi du projet ({len(archive) // 1024} Ko) et construction…", flush=True)
        res = construire.remote(archive)
    (sortie / "journal.txt").write_text(res["journal"])
    if res["code"] != 0 or "apk" not in res:
        lignes = [l for l in res["journal"].splitlines() if re.search(r"^e: |error:|ERROR|FAILURE|What went wrong|Missing class", l)]
        print("\n".join(lignes[:60]) or res["journal"][-4000:])
        print(f"ÉCHEC (code {res['code']}) — journal complet : {sortie / 'journal.txt'}")
        return 1
    apk = sortie / f"voix-la-{version()}-non-signe.apk"
    apk.write_bytes(res["apk"])
    if "mapping" in res:
        (sortie / "mapping.txt").write_bytes(res["mapping"])
    print(f"APK non signé : {apk} ({len(res['apk']) / 1e6:.1f} Mo)")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
