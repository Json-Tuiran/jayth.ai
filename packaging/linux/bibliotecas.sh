#!/bin/bash
# Bibliotecas del sistema que necesita Qt en Ubuntu para probar y compilar Jayth (las usan release.yml y pruebas.yml).
set -euo pipefail
sudo apt-get update
sudo apt-get install -y libxcb-cursor0 libxkbcommon-x11-0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-randr0 \
  libxcb-render-util0 libxcb-shape0 libxcb-xinerama0 libxcb-xfixes0 libegl1 libfontconfig1 libdbus-1-3 file \
  libnss3 libnspr4 libasound2 libxcomposite1 libxdamage1 libxrandr2 libxtst6 libxkbfile1 libxshmfence1 libgbm1 \
  libpulse0 libpulse-mainloop-glib0 libspeechd2 \
  libva2 libva-drm2 libva-x11-2 libvdpau1
# (libva/libvdpau: sin ellas la parte multimedia de Qt no carga su FFmpeg y no se puede montar vídeo)
