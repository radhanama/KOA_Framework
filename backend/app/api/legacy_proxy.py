from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx
from fastapi import HTTPException, UploadFile, status


@dataclass(slots=True)
class LegacyApiProxy:
    base_url: str
    timeout_seconds: float = 300.0

    async def get(self, path: str) -> Any:
        return await self.request("GET", path)

    async def post_json(self, path: str, payload: Any) -> Any:
        return await self.request("POST", path, json=payload)

    async def post_multipart(
        self,
        path: str,
        *,
        data: dict[str, str],
        files: list[UploadFile],
    ) -> Any:
        prepared_files: list[tuple[str, tuple[str, bytes, str]]] = []
        for file in files:
            content = await file.read()
            prepared_files.append(
                (
                    "files",
                    (
                        file.filename or "upload.bin",
                        content,
                        file.content_type or "application/octet-stream",
                    ),
                )
            )
        return await self.request("POST", path, data=data, files=prepared_files)

    async def request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            async with httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout_seconds,
            ) as client:
                response = await client.request(method, path, **kwargs)
        except httpx.HTTPError as error:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Legacy v1 API proxy failed: {error}",
            ) from error

        if response.status_code >= 400:
            raise HTTPException(
                status_code=response.status_code,
                detail=response.text or "Legacy v1 API request failed.",
            )

        content_type = response.headers.get("content-type", "")
        if "application/json" in content_type:
            return response.json()
        return response.text
