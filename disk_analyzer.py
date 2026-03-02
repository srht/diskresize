import argparse
import csv
import json
import os
import shutil
import sys
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Tuple


@dataclass
class ItemInfo:
    kind: str  # "folder" or "file"
    path: str
    size_bytes: int
    percent: float = 0.0


DEFAULT_IGNORE_DIRS = {
    r"C:\Windows",
    r"C:\Program Files",
    r"C:\Program Files (x86)",
    r"C:\$Recycle.Bin",
}


def human_readable_size(size: int) -> str:
    step = 1024.0
    units = ["B", "KB", "MB", "GB", "TB"]
    s = float(size)
    for unit in units:
        if s < step or unit == units[-1]:
            return f"{s:.2f} {unit}"
        s /= step


def list_available_drives() -> List[str]:
    drives: List[str] = []
    for code in range(ord("A"), ord("Z") + 1):
        drive = f"{chr(code)}:\\"
        if os.path.exists(drive):
            drives.append(drive)
    return drives


def choose_root_path_interactive() -> str:
    drives = list_available_drives()
    if not drives:
        return os.getcwd()

    print("Bir kök yol belirtmedin. Aşağıdaki sürücüler bulundu:")
    for idx, d in enumerate(drives, start=1):
        print(f"  {idx}. {d}")
    print("Manuel bir klasör yazmak istersen boş bırakıp Enter'a bas.")

    choice = input("Taramak için bir sürücü numarası gir (veya Enter): ").strip()
    if choice.isdigit():
        idx = int(choice)
        if 1 <= idx <= len(drives):
            return drives[idx - 1]

    manual = input("Taramak istediğin klasör yolunu gir (veya Enter ile mevcut klasör): ").strip()
    if manual:
        return manual
    return os.getcwd()


def is_ignored(path: str, ignore_dirs: Iterable[str]) -> bool:
    ap = os.path.abspath(path).lower()
    for ig in ignore_dirs:
        if ap.startswith(os.path.abspath(ig).lower()):
            return True
    return False


def scan_path(
    root_path: str,
    depth_limit: Optional[int] = None,
    min_size_bytes: int = 0,
    ignore_dirs: Optional[Iterable[str]] = None,
) -> Tuple[Dict[str, int], List[Tuple[str, int]]]:
    """
    Belirtilen kök klasörü tarar.

    Returns:
        dir_sizes: klasör yolu -> toplam boyut (alt klasörler dahil)
        file_entries: (dosya_yolu, boyut) listesi
    """
    if ignore_dirs is None:
        ignore_dirs = []

    root_path = os.path.abspath(root_path)
    dir_sizes: Dict[str, int] = {}
    file_entries: List[Tuple[str, int]] = []

    if not os.path.exists(root_path):
        raise FileNotFoundError(f"Kök yol bulunamadı: {root_path}")

    root_depth = root_path.rstrip(os.sep).count(os.sep)

    for current_root, dirnames, filenames in os.walk(root_path, topdown=False, followlinks=False):
        # Derinlik sınırı
        depth = current_root.rstrip(os.sep).count(os.sep) - root_depth
        if depth_limit is not None and depth > depth_limit:
            continue

        # Ignore listesine giren klasörleri atla
        if is_ignored(current_root, ignore_dirs):
            continue

        total_size = 0

        # Alt klasörlerin boyutunu ekle
        for d in dirnames:
            subdir = os.path.join(current_root, d)
            if is_ignored(subdir, ignore_dirs):
                continue
            sub_size = dir_sizes.get(os.path.abspath(subdir), 0)
            total_size += sub_size

        # Dosyaları tara
        for f in filenames:
            fp = os.path.join(current_root, f)
            try:
                if os.path.islink(fp):
                    continue
                size = os.path.getsize(fp)
            except OSError:
                # İzin/erişim hataları vb.
                print(f"Uyarı: Boyut okunamadı: {fp}", file=sys.stderr)
                continue

            total_size += size
            if size >= min_size_bytes:
                file_entries.append((os.path.abspath(fp), size))

        # Bu klasörün toplam boyutunu kaydet
        if total_size >= min_size_bytes:
            dir_sizes[os.path.abspath(current_root)] = total_size

    return dir_sizes, file_entries


def sort_items(
    dir_sizes: Dict[str, int],
    file_entries: List[Tuple[str, int]],
    item_type: str,
    top_n: int,
    root_path: str,
) -> List[ItemInfo]:
    root_abs = os.path.abspath(root_path)
    root_total = dir_sizes.get(root_abs, 0)
    items: List[ItemInfo] = []

    if item_type in ("folders", "both"):
        for path, size in dir_sizes.items():
            # Kök klasörün üstünde kalanları (normalde olmamalı) atla
            if not path.startswith(root_abs):
                continue
            items.append(ItemInfo(kind="folder", path=path, size_bytes=size))

    if item_type in ("files", "both"):
        for path, size in file_entries:
            items.append(ItemInfo(kind="file", path=path, size_bytes=size))

    items.sort(key=lambda i: i.size_bytes, reverse=True)
    if top_n > 0:
        items = items[:top_n]

    # Yüzde hesabı (kök klasör toplamına göre)
    if root_total > 0:
        for it in items:
            it.percent = (it.size_bytes / root_total) * 100.0

    return items


def print_table(items: List[ItemInfo]) -> None:
    if not items:
        print("Gösterilecek öğe bulunamadı.")
        return

    index_width = len(str(len(items)))
    kind_width = max(len(it.kind) for it in items)
    size_width = max(len(human_readable_size(it.size_bytes)) for it in items)
    percent_width = 7

    header = (
        f"{'#':>{index_width}}  "
        f"{'Tür':<{kind_width}}  "
        f"{'Boyut':>{size_width}}  "
        f"{'%':>{percent_width}}  "
        f"Yol"
    )
    print(header)
    print("-" * len(header))

    for idx, it in enumerate(items, start=1):
        size_str = human_readable_size(it.size_bytes)
        percent_str = f"{it.percent:5.2f}"
        print(
            f"{idx:>{index_width}}  "
            f"{it.kind:<{kind_width}}  "
            f"{size_str:>{size_width}}  "
            f"{percent_str:>{percent_width}}  "
            f"{it.path}"
        )


def export_results(
    items: List[ItemInfo],
    output_path: str,
    fmt: Optional[str] = None,
) -> None:
    if not items:
        print("Dışa aktarılacak öğe yok, dosya oluşturulmadı.")
        return

    if fmt is None:
        ext = os.path.splitext(output_path)[1].lower()
        if ext == ".csv":
            fmt = "csv"
        elif ext == ".json":
            fmt = "json"
        else:
            raise ValueError(
                "Çıktı formatı anlaşılamadı. Lütfen .csv veya .json uzantılı bir dosya kullan "
                "veya --output-format ile belirt."
            )

    os.makedirs(os.path.dirname(os.path.abspath(output_path)) or ".", exist_ok=True)

    records = [
        {
            "index": i + 1,
            "kind": it.kind,
            "path": it.path,
            "size_bytes": it.size_bytes,
            "size_human": human_readable_size(it.size_bytes),
            "percent": it.percent,
        }
        for i, it in enumerate(items)
    ]

    if fmt == "csv":
        fieldnames = ["index", "kind", "path", "size_bytes", "size_human", "percent"]
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for row in records:
                writer.writerow(row)
        print(f"Sonuçlar CSV olarak yazıldı: {output_path}")
    elif fmt == "json":
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2)
        print(f"Sonuçlar JSON olarak yazıldı: {output_path}")
    else:
        raise ValueError(f"Bilinmeyen çıktı formatı: {fmt}")


def delete_items_interactive(
    items: List[ItemInfo],
    confirm_each: bool,
) -> None:
    if not items:
        print("Silinecek öğe yok.")
        return

    print()
    print("Silmek istediğin öğelerin indekslerini virgülle ayırarak gir.")
    print("Örnek: 1,3,5  (boş bırakıp Enter'a basarsan iptal edilir)")
    selection = input("Seçim: ").strip()
    if not selection:
        print("Silme işlemi iptal edildi.")
        return

    chosen_indices: List[int] = []
    for part in selection.split(","):
        part = part.strip()
        if not part:
            continue
        if not part.isdigit():
            print(f"Geçersiz indeks: {part}")
            continue
        idx = int(part)
        if 1 <= idx <= len(items):
            chosen_indices.append(idx)
        else:
            print(f"İndeks aralık dışında: {idx}")

    if not chosen_indices:
        print("Geçerli bir indeks girilmedi, silme yapılmadı.")
        return

    # Aynı indeksi tekrar tekrar silmeye çalışmamak için
    chosen_indices = sorted(set(chosen_indices))

    for idx in chosen_indices:
        it = items[idx - 1]
        if confirm_each:
            answer = input(f"Silinsin mi? [{idx}] {it.kind} - {it.path} (E/h): ").strip().lower()
            if answer not in ("e", "evet", "y"):
                print("Atlandı.")
                continue

        try:
            if it.kind == "folder":
                shutil.rmtree(it.path)
            else:
                os.remove(it.path)
            print(f"Silindi: {it.path}")
        except FileNotFoundError:
            print(f"Zaten mevcut değil: {it.path}")
        except PermissionError:
            print(f"İzin hatası, silinemedi: {it.path}")
        except OSError as exc:
            print(f"Hata, silinemedi: {it.path} -> {exc}")


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Belirli bir sürücü veya klasörde en çok yer kaplayan klasör ve dosyaları listeler."
    )
    parser.add_argument(
        "--path",
        type=str,
        help="Taranacak kök klasör veya sürücü (örn. D:\\ veya C:\\Users\\kullanici)",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=30,
        help="En büyük N öğeyi göster (varsayılan: 30).",
    )
    parser.add_argument(
        "--type",
        choices=["folders", "files", "both"],
        default="both",
        help="Sadece klasörler, sadece dosyalar veya ikisi birden.",
    )
    parser.add_argument(
        "--depth",
        type=int,
        default=None,
        help="Maksimum klasör derinliği (0 sadece kök, 1 kök + 1 seviye altı, vb.).",
    )
    parser.add_argument(
        "--min-size-mb",
        type=float,
        default=0.0,
        help="Bu boyuttan küçük klasör/dosyaları hariç tut (MB cinsinden).",
    )
    parser.add_argument(
        "--output",
        type=str,
        help="Sonuçları CSV veya JSON dosyasına yaz (uzantı .csv veya .json olmalı).",
    )
    parser.add_argument(
        "--output-format",
        type=str,
        choices=["csv", "json"],
        help="Çıktı formatını elle belirt (normalde uzantıdan otomatik bulunur).",
    )
    parser.add_argument(
        "--delete",
        action="store_true",
        help="Listeledikten sonra etkileşimli olarak seçilen öğeleri sil.",
    )
    parser.add_argument(
        "--confirm-each",
        action="store_true",
        help="Her öğe için ayrıca silme onayı iste.",
    )
    parser.add_argument(
        "--no-default-ignore",
        action="store_true",
        help="Varsayılan Windows sistem klasörlerini ignore etme.",
    )
    parser.add_argument(
        "--extra-ignore",
        type=str,
        nargs="*",
        help="Ek olarak yok sayılacak klasör yolları (boşlukla ayır).",
    )

    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> None:
    args = parse_args(argv)

    root_path = args.path or choose_root_path_interactive()
    root_path = os.path.abspath(root_path)

    ignore_dirs: List[str] = []
    if not args.no_default_ignore:
        ignore_dirs.extend(DEFAULT_IGNORE_DIRS)
    if args.extra_ignore:
        ignore_dirs.extend(args.extra_ignore)

    min_size_bytes = int(max(args.min_size_mb, 0.0) * 1024 * 1024)

    print(f"Taranan kök yol: {root_path}")
    try:
        dir_sizes, file_entries = scan_path(
            root_path=root_path,
            depth_limit=args.depth,
            min_size_bytes=min_size_bytes,
            ignore_dirs=ignore_dirs,
        )
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)

    items = sort_items(
        dir_sizes=dir_sizes,
        file_entries=file_entries,
        item_type=args.type,
        top_n=args.top,
        root_path=root_path,
    )

    print_table(items)

    if args.output:
        try:
            export_results(items, args.output, fmt=args.output_format)
        except ValueError as exc:
            print(f"Çıktı hatası: {exc}", file=sys.stderr)

    if args.delete:
        delete_items_interactive(items, confirm_each=args.confirm_each)


if __name__ == "__main__":
    main()

