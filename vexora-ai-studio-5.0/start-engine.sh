#!/bin/sh
# VEXORA AI STUDIO 5.0 — liga o motor local de IA (127.0.0.1:8765)
cd "$(dirname "$0")" || exit 1
if command -v python3 >/dev/null 2>&1; then
  exec python3 engine/vexora_engine.py
else
  exec python engine/vexora_engine.py
fi
