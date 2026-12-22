"""One place that turns a confirmed ticket into an action. Used by the page and the command line."""
from . import toolchain
from .calla import Calla
from .sandbox import Refused

def execute(t, sb, conf, calla=None):
    calla = calla or Calla(sb, conf)
    a, g, tid = t["action"], t["args"], t["id"]
    if a == "node_install":
        v, h = toolchain.install(sb); return "Node.js %s installed (sha256 %s...)" % (v, h[:12])
    if a == "new":
        return calla.new(g["project"], g["template"])
    if a == "make":
        return calla.make(g["project"], g["files"], tid, conf.get("model_url"), g.get("publish", True))
    if a == "write_files":
        return calla.write_files(g["project"], g["files"])
    if a == "install":
        rc, out = calla.install(g["project"], tid); return ("ok" if rc == 0 else "failed rc=%s" % rc) + "\n" + out[-1500:]
    if a == "build":
        rc, out = calla.build(g["project"], tid); return ("ok" if rc == 0 else "failed rc=%s" % rc) + "\n" + out[-1500:]
    if a == "publish":
        return calla.publish(g["project"], tid)
    if a == "stop":
        return calla.stop(g["project"], tid)
    if a == "delete":
        calla.stop(g["project"], tid); sb.remove_project(g["project"]); sb.log(ticket=tid, action="delete", project=g["project"]); return "deleted"
    raise Refused("unknown action")
