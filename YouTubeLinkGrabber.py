
#!/usr/bin/env python3

import sys
import json
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

import pytz
from lxml import etree

BASE_DIR = Path(__file__).resolve().parent
INPUT_FILE = BASE_DIR / "youtubeLink.txt"
OUTPUT_EPG = BASE_DIR / "epg.xml"

TZ = pytz.timezone("Europe/London")


def extract_stream(url):
    """Consulta os formatos públicos disponíveis no YouTube."""

    command = [
        sys.executable,
        "-m",
        "yt_dlp",
        "--dump-single-json",
        "--no-warnings",
        "--no-playlist",
        "--no-check-formats",
        url
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=120
    )

    if result.returncode != 0:
        raise RuntimeError(
            result.stderr[-2000:] or "Falha na extração"
        )

    info = json.loads(result.stdout)

    if info.get("is_live") is not True and info.get("live_status") != "is_live":
        raise RuntimeError("O vídeo não está identificado como transmissão ao vivo.")

    formats = info.get("formats", [])

    # Prioriza uma playlist HLS, quando disponível.
    hls = [
        item for item in formats
        if item.get("protocol") == "m3u8_native"
        and item.get("url")
        and item.get("vcodec") != "none"
    ]

    if hls:
        selected = max(
            hls,
            key=lambda item: item.get("height") or 0
        )
    else:
        # Não inventa um endereço HLS quando só há formatos DASH/UMP.
        raise RuntimeError(
            "YouTube não forneceu formato HLS compatível."
        )

    return selected["url"], info


def generate_epg(channels):
    tv = etree.Element("tv")
    tv.set("generator-info-name", "Eletrovision YouTube Live")

    now = datetime.now(TZ).replace(minute=0, second=0, microsecond=0)

    for channel in channels:
        element = etree.SubElement(tv, "channel")
        element.set("id", channel["id"])

        name = etree.SubElement(element, "display-name")
        name.text = channel["name"]

        for index in range(8):
            start = now + timedelta(hours=index * 3)
            end = start + timedelta(hours=3)

            programme = etree.SubElement(tv, "programme")
            programme.set("channel", channel["id"])
            programme.set("start", start.strftime("%Y%m%d%H%M%S %z"))
            programme.set("stop", end.strftime("%Y%m%d%H%M%S %z"))

            title = etree.SubElement(programme, "title")
            title.text = "AO VIVO - " + channel["name"]

            desc = etree.SubElement(programme, "desc")
            desc.text = "Transmissão ao vivo."

    OUTPUT_EPG.write_bytes(
        etree.tostring(tv, pretty_print=True, encoding="utf-8")
    )


def main():
    if not INPUT_FILE.exists():
        raise FileNotFoundError("youtubeLink.txt não encontrado")

    channels = []
    playlist = ["#EXTM3U"]

    lines = INPUT_FILE.read_text(encoding="utf-8").splitlines()

    for line in lines:
        line = line.strip()

        if not line or line.startswith("#"):
            continue

        if not line.startswith("http"):
            parts = [part.strip() for part in line.split("||")]

            if len(parts) != 3:
                raise ValueError("Formato inválido: " + line)

            current = {
                "name": parts[0],
                "id": parts[1],
                "category": parts[2]
            }
            continue

        if "current" not in locals():
            raise ValueError("Nome do canal não informado")

        print("Consultando:", current["name"], file=sys.stderr)

        stream_url, info = extract_stream(line)

        current["title"] = info.get("title", current["name"])

        playlist.append(
            f'#EXTINF:-1 tvg-id="{current["id"]}" '
            f'tvg-name="{current["name"]}" '
            f'group-title="{current["category"]}",'
            f'{current["name"]}'
        )

        playlist.append(stream_url)

        channels.append(current.copy())
        del current

        print("HLS encontrado:", current if False else "OK", file=sys.stderr)

    if not channels:
        raise RuntimeError("Nenhum canal foi atualizado.")

    generate_epg(channels)

    # Só publica a playlist se a extração tiver sido bem-sucedida.
    print("\n".join(playlist))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("ERRO:", error, file=sys.stderr)
        sys.exit(1)
