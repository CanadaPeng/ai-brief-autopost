"""Publish a carousel with the Instagram content publishing API.

Flow: one container per image -> one carousel container -> publish.
The access token is never printed; errors are shown without the URL.
"""
import os
import time

import requests

API_VERSION = os.getenv("IG_API_VERSION", "v24.0")


class InstagramError(RuntimeError):
    pass


class Instagram:
    def __init__(self):
        self.token = os.environ["IG_ACCESS_TOKEN"].strip()
        self.user_id = os.environ["IG_USER_ID"].strip()
        # Tokens from "Instagram Login" start with IG; Facebook/system-user tokens use graph.facebook.com.
        host = "graph.instagram.com" if self.token.startswith("IG") else "graph.facebook.com"
        self.base = f"https://{os.getenv('IG_GRAPH_HOST', host)}/{API_VERSION}"

    def _call(self, method, path, **params):
        params["access_token"] = self.token
        try:
            if method == "GET":
                r = requests.get(f"{self.base}/{path}", params=params, timeout=60)
            else:
                r = requests.post(f"{self.base}/{path}", data=params, timeout=60)
        except requests.RequestException as e:
            raise InstagramError(f"network error calling {path}: {type(e).__name__}") from None
        data = r.json() if r.content else {}
        if not r.ok or "error" in data:
            err = data.get("error", {})
            raise InstagramError(
                f"{path}: HTTP {r.status_code} {err.get('type', '')} "
                f"code={err.get('code')} sub={err.get('error_subcode')} {err.get('message', '')}"
            )
        return data

    def whoami(self):
        return self._call("GET", self.user_id, fields="id,username")

    def _wait(self, container_id, tries=30):
        for _ in range(tries):
            status = self._call("GET", container_id, fields="status_code,status").get("status_code")
            if status == "FINISHED":
                return
            if status in ("ERROR", "EXPIRED"):
                info = self._call("GET", container_id, fields="status")
                raise InstagramError(f"container {status}: {info.get('status')}")
            time.sleep(5)
        raise InstagramError("container not ready in time")

    def publish_carousel(self, image_urls, caption):
        children = []
        for url in image_urls:
            c = self._call("POST", f"{self.user_id}/media", image_url=url, is_carousel_item="true")
            self._wait(c["id"])
            children.append(c["id"])
        parent = self._call(
            "POST", f"{self.user_id}/media",
            media_type="CAROUSEL", children=",".join(children), caption=caption,
        )
        self._wait(parent["id"])
        media = self._call("POST", f"{self.user_id}/media_publish", creation_id=parent["id"])
        link = self._call("GET", media["id"], fields="permalink").get("permalink")
        return media["id"], link
