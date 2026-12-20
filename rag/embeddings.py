"""Эмбеддинги семейства E5 для LangChain.

Модели E5 обучены с префиксами: «passage: » для документов и «query: » для
запросов. Без префиксов качество поиска заметно падает, поэтому штатный
HuggingFaceEmbeddings здесь не подходит — нужна своя обёртка.
"""
from __future__ import annotations

from langchain_core.embeddings import Embeddings
from sentence_transformers import SentenceTransformer

from . import config


class E5Embeddings(Embeddings):
    def __init__(self, model_name: str | None = None, batch_size: int = 32) -> None:
        self.model_name = model_name or config.EMBEDDING_MODEL
        self.batch_size = batch_size
        self.model = SentenceTransformer(self.model_name)
        # Префиксы нужны только моделям e5; для других моделей они отключаются.
        self.use_prefix = "e5" in self.model_name.lower()

    @property
    def dimension(self) -> int:
        return int(self.model.get_sentence_embedding_dimension())

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if self.use_prefix:
            texts = [f"passage: {t}" for t in texts]
        vectors = self.model.encode(
            texts,
            batch_size=self.batch_size,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return vectors.tolist()

    def embed_query(self, text: str) -> list[float]:
        if self.use_prefix:
            text = f"query: {text}"
        vector = self.model.encode(text, normalize_embeddings=True, show_progress_bar=False)
        return vector.tolist()
