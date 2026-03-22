from pathlib import Path
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
RAW_DATA_DIR = SCRIPT_DIR.parent / "raw_data"

HOUSE_FILE = RAW_DATA_DIR / "alonhadat_nha_1500.csv"
LAND_FILE = RAW_DATA_DIR / "alonhadat_dat_o_1500.csv"
APARTMENT_FILE = RAW_DATA_DIR / "alonhadat_can_ho_1500.csv"
OUTPUT_FILE = RAW_DATA_DIR / "alonhadat_merged_all.csv"

COLUMNS = [
    "URL",
    "Tieu_De",
    "Gia_Ban",
    "Loai_Hinh",
    "Dien_Tich",
    "Kich_Thuoc_Va_Huong",
    "Duong_Rong",
    "So_Tang",
    "So_Phong_Ngu",
    "Phuong",
]


def read_csv_safe(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Không tìm thấy file: {path}")

    df = pd.read_csv(path).fillna("")
    for col in COLUMNS:
        if col not in df.columns:
            df[col] = ""
    return df[COLUMNS]


def merge_csv_files() -> None:
    df_house = read_csv_safe(HOUSE_FILE)
    df_land = read_csv_safe(LAND_FILE)
    df_apartment = read_csv_safe(APARTMENT_FILE)

    merged = pd.concat([df_house, df_land, df_apartment], ignore_index=True)

    before = len(merged)
    merged = merged.drop_duplicates(subset=["URL"], keep="first")
    after = len(merged)

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    merged.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

    print("✅ Gộp dữ liệu thành công")
    print(f"- Nhà: {len(df_house)} dòng")
    print(f"- Đất ở: {len(df_land)} dòng")
    print(f"- Căn hộ: {len(df_apartment)} dòng")
    print(f"- Trước khi loại trùng: {before} dòng")
    print(f"- Sau khi loại trùng URL: {after} dòng")
    print(f"- File kết quả: {OUTPUT_FILE}")


if __name__ == "__main__":
    merge_csv_files()
