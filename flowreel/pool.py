"""Spread shots over several gflow profiles from one shared queue.

Each profile runs one job at a time. When a profile hits gflow exit 27
(MediaUploadRejectedError), the usual cause is that the Google account has
never accepted Flow's one-time "Rights to use this image" dialog. gflow will
not click that for you, because it affirms that you hold the rights. So:

  * the profile is taken out of rotation for this run and a fix is printed;
  * its shot goes back on the queue for a healthy profile;
  * if a second profile also rejects the same shot, the input file is the
    likelier problem, so the shot is marked failed and no more profiles are
    taken out over it.

Nothing is charged for a rejected upload.
"""
from __future__ import annotations

import threading
from collections import defaultdict, deque
from typing import Callable

UPLOAD_REJECTED = "upload_rejected"
RC_UPLOAD_REJECTED = 27

RIGHTS_DIALOG_FIX = (
    "profile '{profile}' had an upload rejected (gflow exit 27). Usually this account has not yet "
    "accepted Flow's one-time 'Rights to use this image' dialog. Fix, once per account: run "
    "`gflow auth login --profile {profile}`, open any project on https://flow.google.com, upload "
    "any image by hand with the + button and click Agree. Nothing was charged. "
    "This profile is skipped for the rest of the run."
)

Work = Callable[[dict, str, dict], dict]


def run_pool(shots: list[dict], profiles: list[str], work: Work,
             pause: Callable[[dict], None] = lambda r: None,
             say: Callable[[str], None] = print) -> tuple[list[dict], list[str]]:
    """Run `work(shot, profile, ctx)` for every shot. Returns (results in shot order, blocked profiles).

    `ctx` is a per-profile dict the work function may keep state in (e.g. a warm gflow project id).
    """
    queue = deque(shots)
    lock = threading.Lock()
    rejected_by: dict[str, set[str]] = defaultdict(set)
    results: dict[str, dict] = {}
    blocked: list[str] = []
    contexts: dict[str, dict] = {p: {} for p in profiles}

    def worker(profile: str) -> None:
        while True:
            with lock:
                if not queue:
                    return
                shot = queue.popleft()
            res = work(shot, profile, contexts[profile])
            if res.get("status") == UPLOAD_REJECTED:
                with lock:
                    earlier = rejected_by[shot["id"]]
                    if earlier:
                        results[shot["id"]] = {
                            **res, "status": "failed",
                            "error": f"upload rejected by profiles {', '.join(sorted(earlier | {profile}))}; "
                                     "check the input image (size, format, content)",
                        }
                        continue
                    earlier.add(profile)
                    queue.appendleft(shot)
                    blocked.append(profile)
                say(RIGHTS_DIALOG_FIX.format(profile=profile))
                return
            results[shot["id"]] = res
            pause(res)

    # Rounds: a shot handed back by a blocked profile may arrive after the others went idle.
    healthy = list(profiles)
    while queue and healthy:
        threads = [threading.Thread(target=worker, args=(p,), daemon=True) for p in healthy]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        healthy = [p for p in healthy if p not in blocked]

    for shot in queue:
        results[shot["id"]] = {"id": shot["id"], "status": "pending",
                               "error": "every profile was taken out of rotation; fix them and run again"}
    order = {s["id"]: i for i, s in enumerate(shots)}
    return sorted(results.values(), key=lambda r: order.get(r["id"], 1 << 30)), blocked
