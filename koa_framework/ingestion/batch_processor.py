"""Processador de batches genérico para construção incremental de ontologias.

Este módulo fornece classes base para processar grandes volumes de dados
em lotes (batches), construindo ontologias de forma incremental.
"""

import os
import json
import logging
from typing import List, Dict, Any, Optional, Callable, Generic, TypeVar
from datetime import datetime
from pathlib import Path
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)

T = TypeVar('T')  # Tipo genérico para itens a processar


class BatchProgress:
    """Rastreador de progresso de processamento em batches."""
    
    def __init__(self, total_items: int, batch_size: int):
        self.total_items = total_items
        self.batch_size = batch_size
        self.total_batches = (total_items + batch_size - 1) // batch_size
        self.current_batch = 0
        self.processed_items = 0
        self.start_time = datetime.now()
    
    def update(self, batch_num: int, items_processed: int):
        """Atualiza progresso."""
        self.current_batch = batch_num
        self.processed_items = items_processed
    
    def get_stats(self) -> Dict[str, Any]:
        """Retorna estatísticas de progresso."""
        elapsed = (datetime.now() - self.start_time).total_seconds()
        items_per_sec = self.processed_items / elapsed if elapsed > 0 else 0
        eta_seconds = (self.total_items - self.processed_items) / items_per_sec if items_per_sec > 0 else 0
        
        return {
            "current_batch": self.current_batch,
            "total_batches": self.total_batches,
            "processed_items": self.processed_items,
            "total_items": self.total_items,
            "progress_percent": (self.processed_items / self.total_items * 100) if self.total_items > 0 else 0,
            "elapsed_seconds": elapsed,
            "items_per_second": items_per_sec,
            "eta_seconds": eta_seconds
        }


class CheckpointManager:
    """Gerenciador de checkpoints para recuperação de falhas."""
    
    def __init__(self, checkpoint_dir: str = "./checkpoints"):
        self.checkpoint_dir = Path(checkpoint_dir)
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
        self.checkpoint_file = self.checkpoint_dir / "progress.json"
    
    def save(self, batch_num: int, processed_count: int, metadata: Optional[Dict] = None):
        """Salva checkpoint."""
        checkpoint_data = {
            "last_batch": batch_num,
            "processed_count": processed_count,
            "timestamp": datetime.now().isoformat(),
            "metadata": metadata or {}
        }
        
        with open(self.checkpoint_file, 'w') as f:
            json.dump(checkpoint_data, f, indent=2)
        
        logger.debug(f"Checkpoint salvo: batch {batch_num}")
    
    def load(self) -> Optional[Dict[str, Any]]:
        """Carrega checkpoint se existir."""
        if not self.checkpoint_file.exists():
            logger.info("Nenhum checkpoint encontrado.")
            return None
        
        try:
            with open(self.checkpoint_file, 'r') as f:
                checkpoint_data = json.load(f)
            logger.info(f"Checkpoint encontrado: batch {checkpoint_data.get('last_batch', 0)}")
            return checkpoint_data
        except Exception as e:
            logger.error(f"Erro ao carregar checkpoint: {e}")
            return None
    
    def clear(self):
        """Remove checkpoints."""
        if self.checkpoint_file.exists():
            self.checkpoint_file.unlink()
            logger.info("Checkpoints limpos")


class BaseBatchProcessor(ABC, Generic[T]):
    """Classe base abstrata para processamento em batches.
    
    Subclasses devem implementar os métodos abstratos para definir
    a lógica específica de processamento.
    """
    
    DEFAULT_BATCH_SIZE = 50
    
    def __init__(
        self,
        batch_size: int = DEFAULT_BATCH_SIZE,
        checkpoint_dir: str = "./checkpoints",
        enable_checkpoints: bool = True
    ):
        """Inicializa processador de batches.
        
        Args:
            batch_size: Número de itens por batch
            checkpoint_dir: Diretório para checkpoints
            enable_checkpoints: Se True, salva checkpoints
        """
        self.batch_size = batch_size
        self.enable_checkpoints = enable_checkpoints
        self.checkpoint_manager = CheckpointManager(checkpoint_dir) if enable_checkpoints else None
        self.progress: Optional[BatchProgress] = None
    
    @abstractmethod
    def process_batch(self, batch_num: int, items: List[T]) -> Any:
        """Processa um batch de itens.
        
        Args:
            batch_num: Número do batch (0-based)
            items: Lista de itens do batch
            
        Returns:
            Resultado do processamento do batch
        """
        pass
    
    @abstractmethod
    def consolidate_results(self, batch_results: List[Any]) -> Any:
        """Consolida resultados de todos os batches.
        
        Args:
            batch_results: Lista de resultados de cada batch
            
        Returns:
            Resultado consolidado final
        """
        pass
    
    def process_all(
        self,
        items: List[T],
        progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
        resume_from_checkpoint: bool = True
    ) -> Any:
        """Processa todos os itens em batches.
        
        Args:
            items: Lista completa de itens a processar
            progress_callback: Função callback(progress_stats)
            resume_from_checkpoint: Se True, tenta continuar de checkpoint
            
        Returns:
            Resultado consolidado final
        """
        total_items = len(items)
        self.progress = BatchProgress(total_items, self.batch_size)
        
        logger.info(f"Iniciando processamento de {total_items} itens em {self.progress.total_batches} batches")
        logger.info(f"Tamanho do batch: {self.batch_size}")
        
        # Verifica checkpoint
        start_batch = 0
        if resume_from_checkpoint and self.checkpoint_manager:
            checkpoint = self.checkpoint_manager.load()
            if checkpoint:
                start_batch = checkpoint.get("last_batch", 0) + 1
                logger.info(f"Continuando do batch {start_batch}")
        
        # Processa batches
        batch_results = []
        
        for batch_num in range(start_batch, self.progress.total_batches):
            start_idx = batch_num * self.batch_size
            end_idx = min(start_idx + self.batch_size, total_items)
            batch_items = items[start_idx:end_idx]
            
            logger.info(f"Processando batch {batch_num + 1}/{self.progress.total_batches} (itens {start_idx + 1}-{end_idx})")
            
            # Processa batch
            batch_result = self.process_batch(batch_num, batch_items)
            batch_results.append(batch_result)
            
            # Atualiza progresso
            self.progress.update(batch_num + 1, end_idx)
            
            # Callback de progresso
            if progress_callback:
                progress_callback(self.progress.get_stats())
            
            # Salva checkpoint
            if self.checkpoint_manager:
                self.checkpoint_manager.save(
                    batch_num,
                    end_idx,
                    {"total_batches": self.progress.total_batches}
                )
        
        # Consolida resultados
        logger.info("Consolidando resultados finais...")
        final_result = self.consolidate_results(batch_results)
        
        # Limpa checkpoints
        if self.checkpoint_manager:
            self.checkpoint_manager.clear()
        
        logger.info(f"Processamento completo: {total_items} itens processados")
        
        return final_result
    
    def get_progress_stats(self) -> Optional[Dict[str, Any]]:
        """Retorna estatísticas de progresso atuais."""
        return self.progress.get_stats() if self.progress else None
