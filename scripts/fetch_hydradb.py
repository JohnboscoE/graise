"""Fetch the official HydraDB 0.5.0 graph-node binary without Docker.

Reads the published image ghcr.io/hydra-db/hydradb:0.5.0 (linux/amd64) from the
registry, checks every download against a pinned sha256 digest, and writes the
graph-node binary to the path given as the first argument.
"""

import hashlib
import json
import os
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request

REPO = "hydra-db/hydradb"
MANIFEST = "sha256:9d946e9ff1cbd77bba85a1927a724afb7d4e52a605cd3dc23ac3b39e189a920d"
MEMBER = "usr/local/bin/graph-node"
LAYER_INDEX = 2  # the Dockerfile's COPY of graph-node


class DropAuthOnRedirect(urllib.request.HTTPRedirectHandler):
    """The registry redirects blobs to a CDN, which must not get our token."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None:
            new.headers.pop("Authorization", None)
        return new


opener = urllib.request.build_opener(DropAuthOnRedirect)


def fetch(path: str, token: str, digest: str, out) -> None:
    req = urllib.request.Request(
        f"https://ghcr.io/v2/{REPO}/{path}",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.oci.image.manifest.v1+json, */*",
        },
    )
    sha = hashlib.sha256()
    with opener.open(req, timeout=300) as resp:
        while block := resp.read(1 << 20):
            sha.update(block)
            out.write(block)
    if f"sha256:{sha.hexdigest()}" != digest:
        sys.exit(f"digest mismatch for {path}")
    out.seek(0)


def main() -> None:
    dest = sys.argv[1]
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    for wait in (2, 5, 10, 20, None):
        try:
            return install(dest)
        except (urllib.error.URLError, ConnectionError, TimeoutError) as exc:
            if wait is None:
                sys.exit(f"Could not download HydraDB from ghcr.io ({exc}). Check the connection and run it again.")
            print(f"ghcr.io did not answer ({exc}); trying again in {wait} s", flush=True)
            time.sleep(wait)


def install(dest: str) -> None:
    with opener.open(f"https://ghcr.io/token?scope=repository:{REPO}:pull", timeout=60) as resp:
        token = json.load(resp)["token"]
    with tempfile.TemporaryFile() as manifest_file:
        fetch(f"manifests/{MANIFEST}", token, MANIFEST, manifest_file)
        layer = json.load(manifest_file)["layers"][LAYER_INDEX]["digest"]
    print("Downloading HydraDB 0.5.0 (about 47 MB)...")
    with tempfile.TemporaryFile() as blob:
        fetch(f"blobs/{layer}", token, layer, blob)
        with tarfile.open(fileobj=blob, mode="r:gz") as tar:
            src = tar.extractfile(MEMBER)
            partial = dest + ".partial"
            with open(partial, "wb") as out:
                while block := src.read(1 << 20):
                    out.write(block)
    os.chmod(partial, 0o755)
    os.replace(partial, dest)
    print(f"Installed {dest}")


if __name__ == "__main__":
    main()
