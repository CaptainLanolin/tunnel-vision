"""Writes THIRD_PARTY_NOTICES.txt: the licenses of everything bundled into TunnelVision.exe.
Run with the build environment's Python: .venv-build\\Scripts\\python tools\\third_party_notices.py"""
import sys
from importlib import metadata
from pathlib import Path

PACKAGES = ["pywebview", "pythonnet", "clr_loader", "bottle", "proxy_tools", "cffi", "pycparser", "typing_extensions"]
WEBVIEW2 = """Copyright (C) Microsoft Corporation. All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are
met:

   * Redistributions of source code must retain the above copyright
notice, this list of conditions and the following disclaimer.
   * Redistributions in binary form must reproduce the above
copyright notice, this list of conditions and the following disclaimer
in the documentation and/or other materials provided with the
distribution.
   * The name of Microsoft Corporation, or the names of its contributors
may not be used to endorse or promote products derived from this
software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS
"AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT
LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR
A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT
OWNER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT
LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE,
DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY
THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
(INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
"""
SEP = "\n" + "=" * 78 + "\n"


def license_text(dist):
    files = [f for f in (dist.files or []) if "licen" in f.name.lower() or f.name.lower().startswith(("copying", "notice"))]
    texts = [Path(dist.locate_file(f)).read_text(encoding="utf-8", errors="replace").strip() for f in files]
    if texts:
        return "\n\n".join(texts)
    return f"License: {dist.metadata.get('License') or dist.metadata.get('License-Expression')} (no license file shipped with the package)"


out = ["Third-party software bundled with Tunnel Vision",
       "",
       "Tunnel Vision itself is MIT-licensed (see LICENSE.txt). TunnelVision.exe bundles the components below."]
py = Path(sys.base_prefix) / "LICENSE.txt"
py_text = py.read_text(encoding="utf-8").strip() if py.exists() else "See https://docs.python.org/3/license.html"
out += [SEP, f"Python {sys.version.split()[0]} runtime (Python Software Foundation License)", "", py_text]
for name in PACKAGES:
    d = metadata.distribution(name)
    out += [SEP, f"{d.metadata['Name']} {d.version}", "", license_text(d)]
out += [SEP, "Microsoft WebView2 SDK (Microsoft.Web.WebView2.Core.dll, Microsoft.Web.WebView2.WinForms.dll, WebView2Loader.dll), shipped inside pywebview",
        "Source: https://www.nuget.org/packages/Microsoft.Web.WebView2", "", WEBVIEW2.strip()]
Path("THIRD_PARTY_NOTICES.txt").write_text("\n".join(out) + "\n", encoding="utf-8")
print("wrote THIRD_PARTY_NOTICES.txt")
