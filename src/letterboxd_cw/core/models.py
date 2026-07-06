"""Pydantic data models shared across the letterboxd-cw pipeline."""

from pydantic import BaseModel, ConfigDict, Field

# CSV column headers used by Letterboxd's native list export, plus the
# ``Original Name`` column we add so foreign-language titles survive a
# ``scrape -> CSV -> analyse`` round-trip.
CSV_HEADERS = ("Date", "Name", "Year", "Letterboxd URI", "Original Name")


class MovieRecord(BaseModel):
    """A single movie row as produced by ``scrape`` / consumed by ``analyse``."""

    model_config = ConfigDict(populate_by_name=True)

    date: str = ""
    name: str
    year: int | None = None
    letterboxd_uri: str = ""
    original_name: str | None = None

    def to_csv_row(self) -> dict[str, str]:
        """Serialise to a dict keyed by Letterboxd's CSV headers."""
        return {
            "Date": self.date,
            "Name": self.name,
            "Year": "" if self.year is None else str(self.year),
            "Letterboxd URI": self.letterboxd_uri,
            "Original Name": self.original_name or "",
        }


class TriggerStat(BaseModel):
    """One content-warning trigger as reported for a specific movie."""

    href: str
    name: str
    category: str = ""
    motivation: str | None = None
    positive: int = 0
    negative: int = 0

    @property
    def valuations(self) -> int:
        """Total number of yes + no votes."""
        return self.positive + self.negative

    @property
    def positive_percent(self) -> float:
        """Percentage of votes that answered 'yes' (0.0 when no votes)."""
        return 0.0 if self.valuations == 0 else self.positive / self.valuations * 100


class AnalysedMovie(MovieRecord):
    """A movie enriched with DoesTheDogDie trigger statistics."""

    doesthedogdie_uri: str | None = None
    triggers: dict[str, TriggerStat] = Field(default_factory=dict)
    excluded: bool | None = None


class TriggerDef(BaseModel):
    """A trigger definition from the DoesTheDogDie taxonomy (``triggers.json``)."""

    href: str
    name: str
    category: str = ""
    supercategory: str = ""
    description: str = ""
    keywords: str = ""
