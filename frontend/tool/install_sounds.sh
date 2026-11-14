#!/usr/bin/env bash
# Installs the V3 sounds (brief 7.4). Usage, from frontend/:
#   tool/install_sounds.sh /path/to/folder   # any of n, ns, yes, no, fr, exp .mp3
# Trim leading/trailing silence first; see assets/sounds/README.md.
set -euo pipefail

src="${1:?Pass the folder that holds the .mp3 files (n ns yes no fr exp)}"
found=0

for name in n ns yes no fr exp; do
  [[ -f "$src/$name.mp3" ]] || continue
  found=1
  # In-app playback.
  cp "$src/$name.mp3" "assets/sounds/$name.mp3"
  echo "Installed $name"
  # Push sounds (N, EXP) also play outside Flutter.
  if [[ "$name" == n || "$name" == exp ]]; then
    # Android notification channel sound; Android plays mp3 from raw.
    cp "$src/$name.mp3" "android/app/src/main/res/raw/$name.mp3"
    # iOS push sounds must be bundled as .caf/.aiff/.wav and under 30 seconds.
    mkdir -p ios/Runner/Sounds
    afconvert -f caff -d LEI16@44100 "$src/$name.mp3" "ios/Runner/Sounds/$name.caf"
    secs=$(afinfo "ios/Runner/Sounds/$name.caf" | awk '/estimated duration/ {print int($3)}')
    if [[ "${secs:-0}" -ge 30 ]]; then
      echo "Warning: $name is ${secs}s; iOS push sounds must be under 30s." >&2
    fi
    echo "  + res/raw/$name.mp3, ios/Runner/Sounds/$name.caf (add to the Runner target if new)"
  fi
done

[[ $found == 1 ]] || { echo "No sound files in $src" >&2; exit 1; }
echo "Push sounds: flip FeatureFlags.notificationSound / timerSound and list them in NUDGE_CUSTOM_SOUNDS on the backend."
