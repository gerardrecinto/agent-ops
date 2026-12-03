"""Tools the agents may call. All file access is confined to a root directory."""
import os
import re
import shutil


class ToolError(Exception):
    pass


class Tools:
    def __init__(self, root):
        self.root = os.path.realpath(root)
        self.registry = {
            "list_dir": self.list_dir,
            "read_file": self.read_file,
            "log_summary": self.log_summary,
            "disk_usage": self.disk_usage,
        }

    def _safe(self, rel):
        p = os.path.realpath(os.path.join(self.root, rel))
        if p != self.root and not p.startswith(self.root + os.sep):
            raise ToolError("path escapes root: " + rel)
        return p

    def call(self, name, args):
        if name not in self.registry:
            raise ToolError("unknown tool: " + name)
        return self.registry[name](**args)

    def list_dir(self, path="."):
        p = self._safe(path)
        if not os.path.isdir(p):
            raise ToolError("not a directory: " + path)
        return sorted(os.listdir(p))

    def read_file(self, path, max_bytes=4000):
        p = self._safe(path)
        if not os.path.isfile(p):
            raise ToolError("no such file: " + path)
        with open(p, errors="replace") as f:
            return f.read(max_bytes)

    def log_summary(self, path):
        p = self._safe(path)
        if not os.path.isfile(p):
            raise ToolError("no such file: " + path)
        levels, errors = {}, {}
        with open(p, errors="replace") as f:
            for line in f:
                m = re.search(r"\b(DEBUG|INFO|WARN|WARNING|ERROR|FATAL)\b", line)
                if not m:
                    continue
                lv = "WARN" if m.group(1) == "WARNING" else m.group(1)
                levels[lv] = levels.get(lv, 0) + 1
                if lv in ("ERROR", "FATAL"):
                    msg = re.sub(r"\d+", "N", line.split(m.group(1), 1)[1].strip())
                    errors[msg] = errors.get(msg, 0) + 1
        top = sorted(errors.items(), key=lambda kv: -kv[1])[:3]
        return {"levels": levels, "top_errors": [{"message": k, "count": v} for k, v in top]}

    def disk_usage(self, path="."):
        u = shutil.disk_usage(self._safe(path))
        return {"total_gb": round(u.total / 1e9, 1), "used_pct": round(100 * u.used / u.total, 1)}
