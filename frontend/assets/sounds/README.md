# FaFo sounds (V3 brief 7.4)

Six MP3s, named exactly:

| File      | Sound              | When                                             | Plays via            |
|-----------|--------------------|--------------------------------------------------|----------------------|
| `n.mp3`   | Notification (N)   | Receiver, when a nudge arrives                   | Push (channel / APNs) |
| `ns.mp3`  | Nudge sent (NS)    | Sender, when the nudge goes out                  | In app               |
| `yes.mp3` | Yes tap (YN)       | On tapping Yes                                   | In app               |
| `no.mp3`  | No tap (YN)        | On tapping No                                    | In app               |
| `fr.mp3`  | I'm free (FR)      | On switching "I'm free rn" on                    | In app               |
| `exp.mp3` | Timer going off    | A timer hits zero (expiry, go time)              | Push + in app        |

**Installed (8 Nov 2026):** `ns`, `yes`, `no`, `fr`, from the client's
"Sounds" folder. Leading/trailing silence was trimmed so they play on the tap.
The client's single "Yes and No" file held two sounds: the first is `yes`, the
second `no`. `FeatureFlags.inAppSounds` is on.

**Installed (15 Nov 2026):** `n`, the arrival sound (client's WhatsApp audio
of 14 Nov), lifted to a -1.7 dB peak (it came in at -13.8). Also in Android
`res/raw/n.mp3` (channel `fafo_nudge_n_v1`) and `ios/Runner/Sounds/n.caf`
(already in the Runner target). `FeatureFlags.notificationSound` is on. iOS
pushes play it once the backend has `NUDGE_CUSTOM_SOUNDS=n`; only set that
once an iOS build with `n.caf` is out.

**Still missing:** `exp.mp3` (timer going off). Until it lands, expiry and
go-time pushes use the system sound and the in-app timer sound is skipped.
When it arrives, trim any silence and run `tool/install_sounds.sh <folder>`
from `frontend/` with `exp.mp3` in the folder. It copies it here, into Android
`res/raw`, and converts it to `.caf` for iOS. Then add
`ios/Runner/Sounds/exp.caf` to the Runner target (Copy Bundle Resources), flip
`FeatureFlags.timerSound` to `true`, and set `NUDGE_CUSTOM_SOUNDS=n,exp` on the
backend.
