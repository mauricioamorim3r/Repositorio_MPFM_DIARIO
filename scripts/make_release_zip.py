from __future__ import annotations

import datetime as dt
import argparse
import fnmatch
import json
import os
import shutil
import sqlite3
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RELEASE_DIR = ROOT / "build" / "release"

SOURCE_DIRS = [
    "repositories",
    "routes",
    "scripts",
    "services",
    "static",
    "templates",
    "docs",
    "design-system",
]

ROOT_FILES = [
    "app_config.py",
    "db_schema.py",
    "import_recent_reports.py",
    "index.html",
    "INICIAR LOCAL.bat",
    "iniciar.bat",
    "iniciar.sh",
    "iniciar_simples.bat",
    "iniciar_rede.bat",
    "iniciar_standalone.py",
    "iniciar_com_shell.ps1",
    "MPFM.bat",
    "mpfm_engine.py",
    "pytest.ini",
    "README.md",
    "README_EXECUCAO.txt",
    "recon_engine.py",
    "requirements.txt",
    "requirements-core.txt",
    "server.py",
    "start_app.ps1",
    "start_app_network.ps1",
    "startup.sh",
]

EXCLUDE_DIR_NAMES = {
    ".git",
    ".github",
    ".playwright-mcp",
    ".pytest_cache",
    ".venv",
    ".venv-1",
    ".vscode",
    "__pycache__",
    "node_modules",
    "dist",
    "release",
}

EXCLUDE_FILE_PATTERNS = [
    "*.pyc",
    "*.pyo",
    "*.tmp",
    "*.log",
    ".env",
    ".tmp_*",
    "*-lt-*.db",
    "*-lt-*.json",
    "*-lt-*.xlsx",
    "*.vsix",
    "dashboard-anp-radar*.zip",
    "materialcursompfm.zip",
]

PAINEL_KEEP_ROOT_FILES = {
    "MANIFESTO_ARQUIVOS_APLICACAO.md",
    "INSTRUCOES_TESTE.md",
    "start-radar-anp.bat",
    "requirements.txt",
    "package.json",
    "package-lock.json",
    "index.html",
}

PAINEL_KEEP_DIRS = {
    "config",
    "data",
    "docs",
    "public",
    "scripts",
    "server",
    "src",
    "templates",
    "tests",
}


def _skip_path(path: Path) -> bool:
    parts = set(path.parts)
    if parts & EXCLUDE_DIR_NAMES:
        return True
    name = path.name
    return any(fnmatch.fnmatch(name, pattern) for pattern in EXCLUDE_FILE_PATTERNS)


def _copy_file(src: Path, dst: Path) -> int:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return 1


def _copy_tree(src: Path, dst: Path) -> int:
    if not src.exists():
        return 0
    count = 0
    for path in src.rglob("*"):
        rel = path.relative_to(src)
        if _skip_path(rel) or _skip_path(path):
            if path.is_dir():
                continue
            continue
        if path.is_file():
            count += _copy_file(path, dst / rel)
    return count


def _snapshot_sqlite(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    source = sqlite3.connect(src)
    try:
        target = sqlite3.connect(dst)
        try:
            source.backup(target)
        finally:
            target.close()
    finally:
        source.close()


def _copy_data(stage: Path, database_source: Path | None = None) -> int:
    data_src = ROOT / "data"
    data_dst = stage / "data"
    count = 0
    db = database_source or (data_src / "mpfm_local.db")
    if db.exists():
        _snapshot_sqlite(db, data_dst / "mpfm_local.db")
        count += 1
    for src in sorted(data_src.glob("cadastro.json")) + sorted(data_src.glob("state_*.json")):
        if "-lt-" not in src.name:
            count += _copy_file(src, data_dst / src.name)
    prefs = data_src / "user_prefs.json"
    if prefs.exists():
        try:
            payload = json.loads(prefs.read_text(encoding="utf-8"))
        except Exception:
            payload = {}
        monitor = payload.get("auto_folder_monitor") or {}
        monitor["enabled"] = False
        monitor["folders"] = []
        payload["auto_folder_monitor"] = monitor
        payload.pop("__test_sentinel", None)
        (data_dst / "user_prefs.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        count += 1
    uploads = data_src / "uploads"
    if uploads.exists():
        count += _copy_tree(uploads, data_dst / "uploads")
    return count


def _copy_painel_operador(stage: Path) -> int:
    src = ROOT / "Painel_Operador" / "dashboard-anp-radar"
    if not src.exists():
        return 0
    dst = stage / "Painel_Operador" / "dashboard-anp-radar"
    count = 0
    for name in PAINEL_KEEP_ROOT_FILES:
        f = src / name
        if f.exists() and f.is_file() and not _skip_path(f):
            count += _copy_file(f, dst / name)
    for name in PAINEL_KEEP_DIRS:
        d = src / name
        if d.exists() and d.is_dir():
            count += _copy_tree(d, dst / name)
    return count


def _copy_twin(stage: Path) -> int:
    count = 0
    index = ROOT / "twin" / "index.html"
    if index.exists():
        count += _copy_file(index, stage / "twin" / "index.html")
    assets = ROOT / "twin" / "assets" / "a02"
    if assets.exists():
        count += _copy_tree(assets, stage / "twin" / "assets" / "a02")
    return count


def _write_release_notes(stage: Path, included: dict[str, int], database_source: Path) -> None:
    lines = [
        "# MPFM Manager - pacote local para homologacao operacional",
        "",
        f"Gerado em: {dt.datetime.now().isoformat(timespec='seconds')}",
        "",
        "## Como iniciar",
        "",
        "1. Extraia a pasta em um disco local da maquina de homologacao.",
        "2. Instale Python 3.11+ se ainda nao estiver instalado.",
        "3. Execute `iniciar_simples.bat`; ele instala as dependencias essenciais se faltarem.",
        "4. Acesse `http://127.0.0.1:8765`; o modo local nao solicita login adicional.",
        "5. Use Upload/Importacao para carregar os PDFs e TXTs a partir das pastas dessa maquina.",
        "",
        "## Dados e arquivos incluidos",
        "",
        f"- Banco: snapshot SQLite de `{database_source}`.",
        "- Agosto e setembro de 2026 estao preparados para reimportacao; os demais meses foram preservados.",
    ]
    for key, value in included.items():
        lines.append(f"- {key}: {value} arquivo(s)")
    lines.extend(
        [
            "",
            "## Excluido de proposito",
            "",
            "- Ambientes virtuais, caches Python, logs temporarios e screenshots.",
            "- `data/backups`, bancos duplicados `*-lt-*`, `data/outputs` e pacotes antigos.",
            "- Builds portateis anteriores em `dist`.",
            "- Massa bruta pesada do Painel Operador, mantendo apenas o modulo `dashboard-anp-radar` sem `node_modules`, `MODELOS`, builds e zips.",
            "- Prototipos internos pesados do Twin, mantendo apenas `twin/index.html` e `twin/assets/a02` usados pela aplicacao.",
            "- PDFs/TXTs da pasta de origem e arquivos temporarios de upload.",
            "- `.env` e demais arquivos locais/sensiveis.",
        ]
    )
    (stage / "RELEASE_NOTES_LOCAL.md").write_text("\n".join(lines), encoding="utf-8")
    (stage / "INSTRUCOES_PACOTE_LOCAL.txt").write_text(
        "MPFM MANAGER - HOMOLOGACAO LOCAL\n\n"
        "1. Extraia todo o ZIP para uma pasta local, fora de uma pasta sincronizada.\n"
        "2. Tenha Python 3.11 ou superior instalado.\n"
        "3. Execute iniciar_simples.bat e aguarde a verificacao das dependencias.\n"
        "4. A aplicacao abre em http://127.0.0.1:8765, sem login adicional neste modo local.\n"
        "5. Na tela Upload/Importacao, selecione os PDFs e TXTs da maquina e confira o resultado\n"
        "   da carga antes de iniciar a homologacao entre telas e relatorios.\n\n"
        "O pacote contem uma copia consistente do banco MPFM existente e do cadastro vigente.\n"
        "Os arquivos de origem PDF/TXT nao estao incluidos; selecione-os na maquina de destino.\n"
        "O modo local atende somente esta maquina. Nao use iniciar_rede.bat para este teste.\n",
        encoding="utf-8",
    )


def build_release(database_source: Path | None = None) -> Path:
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    stage = RELEASE_DIR / f"MPFM_NOVO_RELEASE_{stamp}"
    zip_path = RELEASE_DIR / f"MPFM_NOVO_RELEASE_{stamp}.zip"
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True, exist_ok=True)

    included: dict[str, int] = {}
    root_count = 0
    for name in ROOT_FILES:
        src = ROOT / name
        if src.exists() and src.is_file():
            root_count += _copy_file(src, stage / name)
    included["arquivos raiz"] = root_count
    for name in SOURCE_DIRS:
        included[name] = _copy_tree(ROOT / name, stage / name)
    database_source = (database_source or (ROOT / "data" / "mpfm_local.db")).resolve()
    if not database_source.is_file():
        raise FileNotFoundError(f"Banco para o pacote nao encontrado: {database_source}")
    included["data minima"] = _copy_data(stage, database_source)
    included["Painel_Operador/dashboard-anp-radar"] = _copy_painel_operador(stage)
    included["twin runtime"] = _copy_twin(stage)
    _write_release_notes(stage, included, database_source)

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for path in stage.rglob("*"):
            if path.is_file():
                zf.write(path, path.relative_to(stage))
    shutil.rmtree(stage)
    return zip_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gera o ZIP local de distribuicao do MPFM.")
    parser.add_argument("--database", type=Path, default=None, help="Banco SQLite de origem do snapshot do pacote.")
    args = parser.parse_args()
    release = build_release(args.database)
    print(release)
