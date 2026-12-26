"""Schema dati canonico per i bivacchi del Triveneto (Veneto, Trentino-Alto Adige, Friuli-Venezia Giulia)."""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


class StatoBivacco(str, Enum):
    """Stato di apertura/agibilità di un bivacco."""

    APERTO = "aperto"
    CHIUSO = "chiuso"
    INAGIBILE = "inagibile"
    IN_MANUTENZIONE = "in_manutenzione"
    SCONOSCIUTO = "sconosciuto"


class Bivacco(BaseModel):
    """Modello dati normalizzato di un bivacco alpino (Veneto, Trentino-Alto Adige, Friuli-Venezia Giulia)."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        from_attributes=True,
        use_enum_values=True,
    )

    id: str = Field(
        ...,
        min_length=1,
        max_length=100,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
        description="Identificativo univoco slug del bivacco (es. 'bivacco-fanton')",
    )
    nome: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Nome completo del bivacco",
    )
    gruppo_montuoso: str = Field(
        ...,
        min_length=1,
        max_length=150,
        description="Gruppo o massiccio montuoso di appartenenza",
    )
    comune: str = Field(
        ...,
        min_length=1,
        max_length=120,
        description="Comune in cui si trova il bivacco",
    )
    provincia: str = Field(
        ...,
        min_length=2,
        max_length=2,
        description="Sigla della provincia a 2 lettere (Veneto, Trentino-Alto Adige, Friuli-Venezia Giulia, es. BL, VI, TV, VR, TN, BZ, PN, UD)",
    )
    quota_m: int = Field(
        ...,
        ge=0,
        le=4000,
        description="Altitudine in metri sul livello del mare",
    )
    posti_letto: Optional[int] = Field(
        default=None,
        ge=0,
        le=100,
        description="Numero di posti letto disponibili",
    )
    lat: float = Field(
        ...,
        ge=-90.0,
        le=90.0,
        description="Latitudine in gradi decimali (WGS84)",
    )
    lon: float = Field(
        ...,
        ge=-180.0,
        le=180.0,
        description="Longitudine in gradi decimali (WGS84)",
    )
    acqua_vicina: Optional[bool] = Field(
        default=None,
        description="Disponibilità di acqua nelle vicinanze",
    )
    stato: StatoBivacco = Field(
        default=StatoBivacco.APERTO,
        description="Stato attuale del bivacco",
    )
    note_accesso: Optional[str] = Field(
        default=None,
        description="Note di accesso, sentieri CAI e tempi di percorrenza",
    )
    fonti_url: list[HttpUrl] = Field(
        default_factory=list,
        description="Lista di URL delle fonti informative",
    )

    @field_validator("provincia")
    @classmethod
    def normalize_provincia(cls, value: str) -> str:
        """Normalizza la sigla della provincia in maiuscolo."""
        normalized = value.strip().upper()
        if len(normalized) != 2 or not normalized.isalpha():
            raise ValueError(
                "La provincia deve essere una sigla di 2 lettere (es. BL, TN, PN)"
            )
        return normalized
