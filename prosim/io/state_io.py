import json
import os
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, Field

from prosim.config.schema import ProsimConfig
from prosim.models.company import GameState


class SaveMetadata(BaseModel):
    save_name: str = Field(description="Display name for this save")
    save_slot: int = Field(ge=0, description="Save slot number (0 = autosave)")
    game_id: str = Field(description="Game identifier")
    current_week: int = Field(ge=1, description="Current game week")
    company_name: str = Field(default="", description="Player's company name")
    total_costs: float = Field(default=0.0, description="Cumulative costs")
    created_at: str = Field(description="ISO timestamp when save was created")
    updated_at: str = Field(description="ISO timestamp when save was last updated")
    version: str = Field(default="0.1.0", description="PROSIM version")


class SavedGame(BaseModel):
    metadata: SaveMetadata
    game_state: GameState
    config: ProsimConfig | None = Field(
        default=None, description="Game configuration (uses defaults if None)"
    )


class SaveError(Exception):
    pass


class LoadError(Exception):
    pass


def get_default_saves_dir() -> Path:
    if os.name == "posix":
        xdg_data = os.environ.get("XDG_DATA_HOME", "")
        if xdg_data:
            saves_dir = Path(xdg_data) / "prosim" / "saves"
        else:
            saves_dir = Path.home() / ".local" / "share" / "prosim" / "saves"
    else:
        app_data = os.environ.get("APPDATA", "")
        if app_data:
            saves_dir = Path(app_data) / "prosim" / "saves"
        else:
            saves_dir = Path.home() / ".prosim" / "saves"

    saves_dir.mkdir(parents=True, exist_ok=True)
    return saves_dir


def get_save_path(slot: int, saves_dir: Path | None = None) -> Path:
    if saves_dir is None:
        saves_dir = get_default_saves_dir()
    return saves_dir / f"save_{slot:02d}.json"


def get_autosave_path(saves_dir: Path | None = None) -> Path:
    if saves_dir is None:
        saves_dir = get_default_saves_dir()
    return saves_dir / "autosave.json"


def save_game(
    game_state: GameState,
    slot: int,
    save_name: str | None = None,
    config: ProsimConfig | None = None,
    saves_dir: Path | None = None,
) -> Path:
    if slot < 1:
        raise SaveError("Save slot must be >= 1")

    company = game_state.get_company(1)
    company_name = company.name if company else ""
    total_costs = company.total_costs if company else 0.0

    now = datetime.now().isoformat()

    save_path = get_save_path(slot, saves_dir)
    created_at = now
    if save_path.exists():
        try:
            existing = load_game(slot, saves_dir)
            created_at = existing.metadata.created_at
        except LoadError:
            pass

    if save_name is None:
        save_name = f"Week {game_state.current_week}"
        if company_name:
            save_name = f"{company_name} - {save_name}"

    metadata = SaveMetadata(
        save_name=save_name,
        save_slot=slot,
        game_id=game_state.game_id,
        current_week=game_state.current_week,
        company_name=company_name,
        total_costs=total_costs,
        created_at=created_at,
        updated_at=now,
    )

    saved_game = SavedGame(
        metadata=metadata,
        game_state=game_state,
        config=config,
    )

    try:
        save_path.parent.mkdir(parents=True, exist_ok=True)

        temp_path = save_path.with_suffix(".tmp")
        with open(temp_path, "w", encoding="utf-8") as f:
            f.write(saved_game.model_dump_json(indent=2))

        temp_path.replace(save_path)

        return save_path

    except OSError as e:
        raise SaveError(f"Failed to save game: {e}") from e


def load_game(
    slot: int,
    saves_dir: Path | None = None,
) -> SavedGame:
    save_path = get_save_path(slot, saves_dir)

    if not save_path.exists():
        raise LoadError(f"No save found in slot {slot}")

    try:
        with open(save_path, encoding="utf-8") as f:
            data = json.load(f)

        return SavedGame.model_validate(data)

    except json.JSONDecodeError as e:
        raise LoadError(f"Corrupt save file in slot {slot}: {e}") from e
    except Exception as e:
        raise LoadError(f"Failed to load game from slot {slot}: {e}") from e


def load_game_from_path(path: Path) -> SavedGame:
    if not path.exists():
        raise LoadError(f"Save file not found: {path}")

    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)

        return SavedGame.model_validate(data)

    except json.JSONDecodeError as e:
        raise LoadError(f"Corrupt save file: {e}") from e
    except Exception as e:
        raise LoadError(f"Failed to load game: {e}") from e


def autosave(
    game_state: GameState,
    config: ProsimConfig | None = None,
    saves_dir: Path | None = None,
) -> Path:
    company = game_state.get_company(1)
    company_name = company.name if company else ""
    total_costs = company.total_costs if company else 0.0

    now = datetime.now().isoformat()

    autosave_path = get_autosave_path(saves_dir)
    created_at = now
    if autosave_path.exists():
        try:
            existing = load_autosave(saves_dir)
            if existing.metadata.game_id == game_state.game_id:
                created_at = existing.metadata.created_at
        except LoadError:
            pass

    metadata = SaveMetadata(
        save_name=f"Autosave - Week {game_state.current_week}",
        save_slot=0,
        game_id=game_state.game_id,
        current_week=game_state.current_week,
        company_name=company_name,
        total_costs=total_costs,
        created_at=created_at,
        updated_at=now,
    )

    saved_game = SavedGame(
        metadata=metadata,
        game_state=game_state,
        config=config,
    )

    try:
        autosave_path.parent.mkdir(parents=True, exist_ok=True)

        temp_path = autosave_path.with_suffix(".tmp")
        with open(temp_path, "w", encoding="utf-8") as f:
            f.write(saved_game.model_dump_json(indent=2))

        temp_path.replace(autosave_path)
        return autosave_path

    except OSError as e:
        raise SaveError(f"Failed to autosave: {e}") from e


def load_autosave(saves_dir: Path | None = None) -> SavedGame:
    autosave_path = get_autosave_path(saves_dir)

    if not autosave_path.exists():
        raise LoadError("No autosave found")

    try:
        with open(autosave_path, encoding="utf-8") as f:
            data = json.load(f)

        return SavedGame.model_validate(data)

    except json.JSONDecodeError as e:
        raise LoadError(f"Corrupt autosave file: {e}") from e
    except Exception as e:
        raise LoadError(f"Failed to load autosave: {e}") from e


def delete_save(slot: int, saves_dir: Path | None = None) -> bool:
    save_path = get_save_path(slot, saves_dir)
    if save_path.exists():
        save_path.unlink()
        return True
    return False


def delete_autosave(saves_dir: Path | None = None) -> bool:
    autosave_path = get_autosave_path(saves_dir)
    if autosave_path.exists():
        autosave_path.unlink()
        return True
    return False


def list_saves(saves_dir: Path | None = None) -> list[SaveMetadata]:
    if saves_dir is None:
        saves_dir = get_default_saves_dir()

    saves = []

    autosave_path = get_autosave_path(saves_dir)
    if autosave_path.exists():
        try:
            saved = load_autosave(saves_dir)
            saves.append(saved.metadata)
        except LoadError:
            pass

    for save_file in saves_dir.glob("save_*.json"):
        try:
            slot_str = save_file.stem.replace("save_", "")
            slot = int(slot_str)
            saved = load_game(slot, saves_dir)
            saves.append(saved.metadata)
        except (ValueError, LoadError):
            pass

    saves.sort(key=lambda m: m.updated_at, reverse=True)
    return saves


def has_autosave(saves_dir: Path | None = None) -> bool:
    return get_autosave_path(saves_dir).exists()


def get_save_info(slot: int, saves_dir: Path | None = None) -> SaveMetadata | None:
    try:
        saved = load_game(slot, saves_dir)
        return saved.metadata
    except LoadError:
        return None


def export_save(
    slot: int,
    output_path: Path,
    saves_dir: Path | None = None,
) -> None:
    save_path = get_save_path(slot, saves_dir)
    if not save_path.exists():
        raise LoadError(f"No save found in slot {slot}")

    try:
        import shutil

        shutil.copy2(save_path, output_path)
    except OSError as e:
        raise SaveError(f"Failed to export save: {e}") from e


def import_save(
    input_path: Path,
    slot: int,
    saves_dir: Path | None = None,
) -> SaveMetadata:
    try:
        saved = load_game_from_path(input_path)
    except LoadError as e:
        raise LoadError(f"Invalid save file: {e}") from e

    saved.metadata.save_slot = slot
    saved.metadata.updated_at = datetime.now().isoformat()

    save_path = get_save_path(slot, saves_dir)
    try:
        save_path.parent.mkdir(parents=True, exist_ok=True)
        with open(save_path, "w", encoding="utf-8") as f:
            f.write(saved.model_dump_json(indent=2))
        return saved.metadata
    except OSError as e:
        raise SaveError(f"Failed to import save: {e}") from e
