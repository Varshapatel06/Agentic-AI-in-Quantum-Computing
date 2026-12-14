"""Store of recent agent runs (trace retrieval). Bounded, thread-safe.

Persistence:
* default (RUNS_DIR unset): in memory only; history is LOST when the server restarts.
* RUNS_DIR=/path: every run is also written as <run_id>.json there and reloaded at startup
  (newest `max_runs` kept; older files are deleted). On Hugging Face Spaces the disk itself is
  wiped on restart unless persistent storage is enabled, so set RUNS_DIR=/data there.

Retrieved runs are returned as REPLAY (mode="replay", original_mode = the mode they ran in),
because they are not re-executed.
"""

import json
import logging
import os
import threading
import time
from collections import OrderedDict
from pathlib import Path
from typing import Optional

from backend.schemas.models import AgentRun, AgentRunRequest
from backend.server.requests import RunSummary

log = logging.getLogger("qagent.api")


class RunStore:
    def __init__(self, max_runs: int = 50, persist_dir: Optional[str] = None) -> None:
        self.max_runs = max_runs
        self.persist_dir = Path(persist_dir) if persist_dir else None
        self._runs: "OrderedDict[str, tuple[AgentRun, RunSummary]]" = OrderedDict()
        self._lock = threading.Lock()
        if self.persist_dir:
            self.persist_dir.mkdir(parents=True, exist_ok=True)
            self._load()

    @property
    def persistent(self) -> bool:
        return self.persist_dir is not None

    def _load(self) -> None:
        files = sorted(self.persist_dir.glob("*.json"), key=lambda p: p.stat().st_mtime)
        for f in files[-self.max_runs:]:
            try:
                data = json.loads(f.read_text())
                run = AgentRun.model_validate(data["run"])
                self._runs[run.run_id] = (run, RunSummary.model_validate(data["summary"]))
            except Exception as exc:  # a corrupt file must not stop the server
                log.warning("skipping unreadable run file %s: %s", f.name, exc)
        for f in files[:-self.max_runs]:
            f.unlink(missing_ok=True)
        log.info("loaded %d stored run(s) from %s", len(self._runs), self.persist_dir)

    def save(self, req: AgentRunRequest, run: AgentRun) -> None:
        summary = RunSummary(run_id=run.run_id, status=run.status, mode=run.mode, prompt=req.prompt,
                             hardware=run.hardware.name, winner_id=run.winner_id, created_at=time.time(),
                             elapsed_ms=run.elapsed_ms)
        with self._lock:
            self._runs[run.run_id] = (run, summary)
            self._runs.move_to_end(run.run_id)
            evicted = []
            while len(self._runs) > self.max_runs:
                evicted.append(self._runs.popitem(last=False)[0])
            if self.persist_dir:
                tmp = self.persist_dir / f".{run.run_id}.tmp"
                tmp.write_text(json.dumps({"run": run.model_dump(mode="json"), "summary": summary.model_dump()}))
                os.replace(tmp, self.persist_dir / f"{run.run_id}.json")  # atomic
                for rid in evicted:
                    (self.persist_dir / f"{rid}.json").unlink(missing_ok=True)

    def get(self, run_id: str) -> Optional[AgentRun]:
        with self._lock:
            item = self._runs.get(run_id)
        if item is None:
            return None
        run = item[0]
        return run.model_copy(update={"mode": "replay", "original_mode": run.original_mode or run.mode})

    def list(self) -> list[RunSummary]:
        with self._lock:
            return [s for _, s in reversed(self._runs.values())]

    def __len__(self) -> int:
        return len(self._runs)
