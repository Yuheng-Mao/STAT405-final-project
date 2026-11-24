import os
import glob
import re

DATA_DIR = os.path.join("..", "amazon_dataset")
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")

def get_file_date_range(filepath):
    min_date = "9999-99-99"
    max_date = "0000-00-00"
    valid_count = 0

    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        header_line = f.readline()
        if not header_line:
            return None, None, 0
        
        headers = header_line.rstrip("\r\n").split("\t")
        try:
            date_idx = headers.index("review_date")
        except ValueError:
            date_idx = 14

        for line in f:
            fields = line.rstrip("\r\n").split("\t")
            if len(fields) > date_idx:
                d = fields[date_idx].strip()
                if DATE_PATTERN.match(d):
                    valid_count += 1
                    if d < min_date:
                        min_date = d
                    if d > max_date:
                        max_date = d

    if valid_count > 0:
        return min_date, max_date, valid_count
    return None, None, 0

def main():
    tsv_files = sorted(glob.glob(os.path.join(DATA_DIR, "amazon_reviews_*.tsv")))
    
    if not tsv_files:
        print(f"No amazon_reviews_*.tsv files found in directory: {DATA_DIR}")
        return

    header_fmt = "{:<50} | {:<12} | {:<12} | {:<12}"
    divider = "-" * 94

    print(header_fmt.format("File Name", "Start Date", "End Date", "Row Count"))
    print(divider)

    for filepath in tsv_files:
        fname = os.path.basename(filepath)
        start, end, count = get_file_date_range(filepath)
        if start and end:
            print(header_fmt.format(fname, start, end, count))
        else:
            print(header_fmt.format(fname, "N/A", "N/A", 0))

if __name__ == "__main__":
    main()
