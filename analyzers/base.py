"""Classe base astratta per tutti gli analyzer."""

from abc import ABC, abstractmethod
from typing import Any


class BaseAnalyzer(ABC):
    """Interfaccia comune per i moduli di analisi."""

    @abstractmethod
    def analizza(self, dati: Any) -> Any:
        """Esegue l'analisi sui dati forniti."""
        ...

    @abstractmethod
    def get_nome_analisi(self) -> str:
        """Restituisce il nome leggibile dell'analisi."""
        ...

    @abstractmethod
    def get_descrizione(self) -> str:
        """Restituisce la descrizione dell'analisi."""
        ...
