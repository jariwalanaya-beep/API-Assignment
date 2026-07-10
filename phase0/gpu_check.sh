#!/bin/bash
# Watch GPU VRAM live while qwen3:14b is running.
# Open two terminals: run this in one, then run a model in the other.

echo "Watching GPU every 2 seconds. Press Ctrl+C to stop."
echo ""
while true; do
    clear
    echo "=== GPU Status ($(date '+%H:%M:%S')) ==="
    nvidia-smi --query-gpu=name,memory.used,memory.total,temperature.gpu,utilization.gpu \
               --format=csv,noheader,nounits | \
    awk -F',' '{printf "  GPU:    %s\n  VRAM:   %s / %s MiB\n  Temp:   %s°C\n  Load:   %s%%\n", $1,$2,$3,$4,$5}'
    echo ""
    echo "  If VRAM > 5000 MiB → qwen3:14b is on GPU ✅"
    echo "  If VRAM < 500 MiB  → model not loaded yet"
    sleep 2
done
