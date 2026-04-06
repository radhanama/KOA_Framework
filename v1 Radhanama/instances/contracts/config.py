"""
Configuration for Contracts Instance

Centralized configuration for the contracts domain.
Adjust these settings for your specific use case.
"""

import os
from pathlib import Path

# =============================================================================
# DOMAIN CONFIGURATION
# =============================================================================

DOMAIN = "contratos"
LANGUAGE = "pt-BR"

# =============================================================================
# DIRECTORIES
# =============================================================================

# Base directory for this instance
INSTANCE_DIR = Path(__file__).parent

# Data directories (relative to instance or absolute)
CONTRACTS_DIR = "./data/contratos"
OUTPUT_DIR = "./data/modelos"

# Competency questions file
COMPETENCY_QUESTIONS_FILE = "./data/KOA_user_information_needs.txt"

# =============================================================================
# LLM CONFIGURATION
# =============================================================================

# Use local LLM (Ollama) or API (Gemini)
USE_LOCAL_LLM = True

# Ollama settings (if USE_LOCAL_LLM = True)
OLLAMA_MODEL = "qwen2.5:3b"
OLLAMA_BASE_URL = "http://localhost:11434"

# Gemini settings (if USE_LOCAL_LLM = False)
GEMINI_API_KEY = os.environ.get("GOOGLE_API_KEY", "")
GEMINI_MODEL = "gemini-2.0-flash-lite"

# =============================================================================
# PIPELINE CONFIGURATION
# =============================================================================

# Which jobs to run (all enabled by default)
ENABLED_JOBS = [
    "onboarding",
    "ontology_bootstrap",
    "bootstrap_guided_onboarding",
    "semantic_unpacking",
    "semantic_bridge",
    "query_engine",
]

# =============================================================================
# BRAZILIAN CONTRACTS SPECIFICS
# =============================================================================

# Common contract types
CONTRACT_TYPES = [
    "prestacao_servicos",
    "licenciamento_software",
    "manutencao",
    "consultoria",
    "desenvolvimento",
]

# Brazilian legal references
LEGAL_REFERENCES = [
    "Lei 8.666/93",   # Licitações (antiga)
    "Lei 14.133/2021", # Nova Lei de Licitações
    "Lei 13.709/2018", # LGPD
]

# Date format
DATE_FORMAT = "DD/MM/YYYY"

# Currency
CURRENCY = "R$"

# CNPJ format
CNPJ_FORMAT = "XX.XXX.XXX/XXXX-XX"

# =============================================================================
# OUTPUT CONFIGURATION
# =============================================================================

# File naming patterns
ONTOLOGY_BOOTSTRAP_FILE = "koa_ontology_bootstrap.ttl"
SEMANTIC_REQUIREMENTS_FILE = "koa_semantic_requirements.yml"
SEMANTIC_BRIDGE_FILE = "KOA_semantic_bridge.ttl"

# Prolog file pattern
PROLOG_FILE_PATTERN = "KOA_{contract_id}_ontology.pl"

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def get_contracts_dir() -> Path:
    """Get absolute path to contracts directory."""
    return Path(CONTRACTS_DIR).absolute()

def get_output_dir() -> Path:
    """Get absolute path to output directory."""
    return Path(OUTPUT_DIR).absolute()

def ensure_directories():
    """Create necessary directories if they don't exist."""
    get_contracts_dir().mkdir(parents=True, exist_ok=True)
    get_output_dir().mkdir(parents=True, exist_ok=True)

def get_config_summary() -> dict:
    """Get configuration summary for display."""
    return {
        "domain": DOMAIN,
        "language": LANGUAGE,
        "contracts_dir": str(get_contracts_dir()),
        "output_dir": str(get_output_dir()),
        "use_local_llm": USE_LOCAL_LLM,
        "model": OLLAMA_MODEL if USE_LOCAL_LLM else GEMINI_MODEL,
        "enabled_jobs": len(ENABLED_JOBS),
    }
