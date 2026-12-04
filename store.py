"""独立轻量 SQLite 持久化缓存与立绘 LRU 管理。

所有运行期数据严格隔离在插件专属数据目录，绝不读写 MaiBot 核心数据库。
"""

from __future__ import annotations

from contextlib import contextmanager
import hashlib
import sqlite3
import threading
import time
from pathlib import Path
from typing import Iterator, Optional


class WikiCacheStore:
    """PRTS 页面文本、重定向映射与立绘缩图本地缓存仓库。"""

    def __init__(self, data_dir: Path, image_max_mb: int = 200) -> None:
        self.data_dir = Path(data_dir)
        self.image_dir = self.data_dir / "images"
        self.db_path = self.data_dir / "arknights_cache.db"
        self.image_max_bytes = max(20, int(image_max_mb)) * 1024 * 1024
        self._lock = threading.Lock()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.image_dir.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS pages (
                    title TEXT PRIMARY KEY,
                    wikitext TEXT NOT NULL,
                    is_operator INTEGER NOT NULL DEFAULT 0,
                    updated_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS redirects (
                    alias TEXT PRIMARY KEY,
                    target TEXT NOT NULL,
                    updated_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS images (
                    cache_key TEXT PRIMARY KEY,
                    file_name TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    source_url TEXT NOT NULL,
                    last_used_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS image_lists (
                    operator_name TEXT PRIMARY KEY,
                    files_json TEXT NOT NULL,
                    updated_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS kv_store (
                    k TEXT PRIMARY KEY,
                    v TEXT NOT NULL,
                    updated_at REAL NOT NULL
                );
                """
            )

    def get_kv(self, key: str, ttl_seconds: float = 0.0) -> Optional[str]:
        """读取持久化 KV（ttl_seconds <= 0 表示永不过期，例如抽卡保底水位）。"""
        now = time.time()
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT v, updated_at FROM kv_store WHERE k = ?",
                (key,),
            ).fetchone()
        if not row:
            return None
        val, updated_at = row
        if ttl_seconds > 0 and (now - float(updated_at)) > ttl_seconds:
            return None
        return str(val)

    def put_kv(self, key: str, value: str) -> None:
        """写入或刷新持久化 KV。"""
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO kv_store(k, v, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(k) DO UPDATE SET
                    v = excluded.v,
                    updated_at = excluded.updated_at
                """,
                (key, value, time.time()),
            )

    def delete_kv_prefix(self, prefix: str) -> int:
        """按前缀清理临时 KV 缓存（不误删用户水位等持久数据）。"""
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM kv_store WHERE k LIKE ?", (f"{prefix}%",))
            return int(cur.rowcount or 0)

    def get_page(self, title: str, ttl_seconds: float) -> Optional[tuple[str, bool]]:
        """读取未过期的页面 Wikitext 缓存，命中返回 (wikitext, is_operator)。"""
        now = time.time()
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT wikitext, is_operator, updated_at FROM pages WHERE title = ?",
                (title,),
            ).fetchone()
        if not row:
            return None
        wikitext, is_operator, updated_at = row
        if ttl_seconds > 0 and (now - float(updated_at)) > ttl_seconds:
            return None
        return str(wikitext), bool(is_operator)

    def put_page(self, title: str, wikitext: str, is_operator: bool) -> None:
        """写入或刷新页面 Wikitext 缓存。"""
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO pages(title, wikitext, is_operator, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(title) DO UPDATE SET
                    wikitext = excluded.wikitext,
                    is_operator = excluded.is_operator,
                    updated_at = excluded.updated_at
                """,
                (title, wikitext, 1 if is_operator else 0, time.time()),
            )

    def get_redirect(self, alias: str, ttl_seconds: float = 86400 * 14) -> Optional[str]:
        """读取 PRTS 重定向缓存。"""
        key = alias.strip().lower()
        if not key:
            return None
        now = time.time()
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT target, updated_at FROM redirects WHERE alias = ?",
                (key,),
            ).fetchone()
        if not row:
            return None
        target, updated_at = row
        if ttl_seconds > 0 and (now - float(updated_at)) > ttl_seconds:
            return None
        return str(target)

    def put_redirect(self, alias: str, target: str) -> None:
        """记录别名到标准 PRTS 词条名的映射。"""
        key = alias.strip().lower()
        if not key or not target.strip():
            return
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO redirects(alias, target, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(alias) DO UPDATE SET
                    target = excluded.target,
                    updated_at = excluded.updated_at
                """,
                (key, target.strip(), time.time()),
            )

    def get_image_list(self, operator_name: str, ttl_seconds: float) -> Optional[str]:
        """读取干员立绘文件名列表 JSON 缓存。"""
        now = time.time()
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT files_json, updated_at FROM image_lists WHERE operator_name = ?",
                (operator_name,),
            ).fetchone()
        if not row:
            return None
        files_json, updated_at = row
        if ttl_seconds > 0 and (now - float(updated_at)) > ttl_seconds:
            return None
        return str(files_json)

    def put_image_list(self, operator_name: str, files_json: str) -> None:
        """保存干员立绘文件名列表 JSON 缓存。"""
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO image_lists(operator_name, files_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(operator_name) DO UPDATE SET
                    files_json = excluded.files_json,
                    updated_at = excluded.updated_at
                """,
                (operator_name, files_json, time.time()),
            )

    def get_image(self, cache_key: str) -> Optional[tuple[bytes, str]]:
        """读取本地立绘字节与图源，并更新 LRU 访问时间。"""
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT file_name, source_url FROM images WHERE cache_key = ?",
                (cache_key,),
            ).fetchone()
            if not row:
                return None
            file_path = self.image_dir / str(row[0])
            if not file_path.is_file():
                conn.execute("DELETE FROM images WHERE cache_key = ?", (cache_key,))
                return None
            conn.execute(
                "UPDATE images SET last_used_at = ? WHERE cache_key = ?",
                (time.time(), cache_key),
            )
        try:
            return file_path.read_bytes(), str(row[1])
        except OSError:
            return None

    def get_image_bytes_many(self, cache_keys: list[str]) -> dict[str, bytes]:
        """批量读取本地缓存图片：单次连接、单次事务，并一次性刷新 LRU 访问时间。"""
        if not cache_keys:
            return {}
        out: dict[str, bytes] = {}
        hit: list[str] = []
        stale: list[str] = []
        marks = ','.join('?' * len(cache_keys))
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                f'SELECT cache_key, file_name FROM images WHERE cache_key IN ({marks})',
                list(cache_keys),
            ).fetchall()
            for key, file_name in rows:
                try:
                    out[str(key)] = (self.image_dir / str(file_name)).read_bytes()
                    hit.append(str(key))
                except OSError:
                    stale.append(str(key))
            if hit:
                now = time.time()
                conn.executemany('UPDATE images SET last_used_at = ? WHERE cache_key = ?', [(now, k) for k in hit])
            if stale:
                conn.executemany('DELETE FROM images WHERE cache_key = ?', [(k,) for k in stale])
        return out

    def put_image_bytes(self, cache_key: str, data: bytes, source_url: str, ext: str = ".png") -> Path:
        """保存立绘字节到本地磁盘，并在超限时执行 LRU 淘汰。"""
        safe_ext = ext if ext.startswith(".") else f".{ext}"
        digest = hashlib.sha256(cache_key.encode("utf-8")).hexdigest()[:24]
        file_name = f"{digest}{safe_ext}"
        file_path = self.image_dir / file_name
        tmp_path = self.image_dir / f"{file_name}.{threading.get_ident()}.tmp"

        with self._lock:
            try:
                tmp_path.write_bytes(data)
                tmp_path.replace(file_path)
            except Exception:
                tmp_path.unlink(missing_ok=True)
                raise
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO images(cache_key, file_name, size_bytes, source_url, last_used_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(cache_key) DO UPDATE SET
                        file_name = excluded.file_name,
                        size_bytes = excluded.size_bytes,
                        source_url = excluded.source_url,
                        last_used_at = excluded.last_used_at
                    """,
                    (cache_key, file_name, len(data), source_url, time.time()),
                )
                self._evict_images_locked(conn)
        return file_path

    def put_image_bytes_many(self, items: list[tuple[str, bytes, str, str]]) -> int:
        """批量保存图片字节到本地磁盘：单次加锁、单次 SQLite 事务与单次 LRU 淘汰，大幅降低冷缓存出图延迟。"""
        if not items:
            return 0
        now = time.time()
        tid = threading.get_ident()
        rows: list[tuple[str, str, int, str, float]] = []
        with self._lock:
            for cache_key, data, source_url, ext in items:
                if not cache_key or not data:
                    continue
                safe_ext = ext if ext.startswith(".") else f".{ext}"
                digest = hashlib.sha256(cache_key.encode("utf-8")).hexdigest()[:24]
                file_name = f"{digest}{safe_ext}"
                file_path = self.image_dir / file_name
                tmp_path = self.image_dir / f"{file_name}.{tid}.tmp"
                try:
                    tmp_path.write_bytes(data)
                    tmp_path.replace(file_path)
                except Exception:
                    tmp_path.unlink(missing_ok=True)
                    continue
                rows.append((cache_key, file_name, len(data), source_url, now))
            if rows:
                with self._connect() as conn:
                    conn.executemany(
                        """
                        INSERT INTO images(cache_key, file_name, size_bytes, source_url, last_used_at)
                        VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(cache_key) DO UPDATE SET
                            file_name = excluded.file_name,
                            size_bytes = excluded.size_bytes,
                            source_url = excluded.source_url,
                            last_used_at = excluded.last_used_at
                        """,
                        rows,
                    )
                    self._evict_images_locked(conn)
        return len(rows)

    def _evict_images_locked(self, conn: sqlite3.Connection) -> None:
        """按 LRU 淘汰最久未使用的立绘缓存，防止磁盘膨胀。"""
        total_row = conn.execute("SELECT COALESCE(SUM(size_bytes), 0) FROM images").fetchone()
        total = int(total_row[0] or 0) if total_row else 0
        if total <= self.image_max_bytes:
            return
        target_bytes = int(self.image_max_bytes * 0.85)
        rows = conn.execute(
            "SELECT cache_key, file_name, size_bytes FROM images ORDER BY last_used_at ASC"
        ).fetchall()
        for cache_key, file_name, size_bytes in rows:
            if total <= target_bytes:
                break
            try:
                (self.image_dir / str(file_name)).unlink(missing_ok=True)
            except OSError:
                pass
            conn.execute("DELETE FROM images WHERE cache_key = ?", (cache_key,))
            total -= int(size_bytes or 0)

    def clear_all(self) -> tuple[int, int, float]:
        """清空全部文本与图片缓存，返回 (清除页面数, 清除图片数, 释放MB数)。"""
        with self._lock, self._connect() as conn:
            p_cnt = int(conn.execute("SELECT COUNT(*) FROM pages").fetchone()[0] or 0)
            i_cnt = int(conn.execute("SELECT COUNT(*) FROM images").fetchone()[0] or 0)
            b_sum = int(conn.execute("SELECT COALESCE(SUM(size_bytes), 0) FROM images").fetchone()[0] or 0)
            conn.executescript(
                "DELETE FROM pages; DELETE FROM redirects; DELETE FROM images; DELETE FROM image_lists;"
            )
            conn.execute("DELETE FROM kv_store WHERE k LIKE 'drops:%' OR k LIKE 'cache:%'")
            # 与 put_image_bytes 使用同一把锁，清理不会删掉新写入的图片。
            for fp in self.image_dir.glob("*"):
                try:
                    if fp.is_file():
                        fp.unlink()
                except OSError:
                    pass
        freed_mb = round(b_sum / (1024 * 1024), 2)
        return p_cnt, i_cnt, freed_mb

    def cleanup_expired(self, page_ttl_seconds: float) -> tuple[int, int]:
        """自动清理过期页面缓存与丢失文件的孤儿图片索引。"""
        now = time.time()
        cutoff = now - max(3600.0, float(page_ttl_seconds))
        removed_pages = 0
        removed_imgs = 0
        with self._lock, self._connect() as conn:
            cur1 = conn.execute("DELETE FROM pages WHERE updated_at < ?", (cutoff,))
            removed_pages += int(cur1.rowcount or 0)
            conn.execute("DELETE FROM image_lists WHERE updated_at < ?", (cutoff,))
            rows = conn.execute("SELECT cache_key, file_name FROM images").fetchall()
            for cache_key, file_name in rows:
                if not (self.image_dir / str(file_name)).is_file():
                    conn.execute("DELETE FROM images WHERE cache_key = ?", (cache_key,))
                    removed_imgs += 1
            self._evict_images_locked(conn)
            conn.execute("PRAGMA optimize")
        return removed_pages, removed_imgs

    def get_stats(self) -> dict[str, float | int]:
        """获取当前本地缓存占用统计。"""
        with self._lock, self._connect() as conn:
            p_cnt = int(conn.execute("SELECT COUNT(*) FROM pages").fetchone()[0] or 0)
            r_cnt = int(conn.execute("SELECT COUNT(*) FROM redirects").fetchone()[0] or 0)
            i_cnt = int(conn.execute("SELECT COUNT(*) FROM images").fetchone()[0] or 0)
            b_sum = int(conn.execute("SELECT COALESCE(SUM(size_bytes), 0) FROM images").fetchone()[0] or 0)
        db_kb = round(self.db_path.stat().st_size / 1024, 1) if self.db_path.is_file() else 0.0
        img_mb = round(b_sum / (1024 * 1024), 2)
        return {
            "pages": p_cnt,
            "redirects": r_cnt,
            "images": i_cnt,
            "image_mb": img_mb,
            "db_kb": db_kb,
        }
