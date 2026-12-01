"""
The "brain" of the dashboard: turns an uploaded CSV / Word / Excel file
into a pandas DataFrame, guesses which columns play which business role
(a revenue/amount column, a date column, a region column, a product
column, ...), and pre-computes every number the dashboard template and
the AI chatbot need.

Everything here is heuristic on purpose -- the app has to work on data
it has never seen before, uploaded by a non-technical user, so it leans
on common-sense column-name keywords first and falls back to "best
guess from the data shape" when names don't help.
"""
import io
import re

import pandas as pd
from docx import Document


class DataAnalysisError(Exception):
    """Raised when a file can't be turned into a usable dashboard."""


# ---------------------------------------------------------------------
# 1. Reading the raw file into a DataFrame
# ---------------------------------------------------------------------

def parse_file_to_dataframe(django_file, file_type):
    django_file.seek(0)
    raw = django_file.read()

    if file_type == 'csv':
        for encoding in ('utf-8-sig', 'utf-8', 'latin-1'):
            try:
                df = pd.read_csv(io.BytesIO(raw), encoding=encoding)
                break
            except (UnicodeDecodeError, pd.errors.ParserError):
                continue
        else:
            raise DataAnalysisError(
                "We couldn't read that CSV file. Please make sure it's a "
                "plain comma-separated file exported from Excel, Sheets, or similar."
            )

    elif file_type == 'xlsx':
        try:
            df = pd.read_excel(io.BytesIO(raw))
        except Exception:
            raise DataAnalysisError("We couldn't read that Excel file. Please check it isn't corrupted.")

    elif file_type == 'docx':
        df = _extract_table_from_docx(raw)

    else:
        raise DataAnalysisError('Unsupported file type.')

    if df is None or df.empty:
        raise DataAnalysisError(
            "We couldn't find any usable data in that file. Please upload a "
            "CSV, Excel file, or a Word document containing a data table."
        )

    return _clean_dataframe(df)


def _extract_table_from_docx(raw_bytes):
    document = Document(io.BytesIO(raw_bytes))
    if not document.tables:
        raise DataAnalysisError(
            "That Word document doesn't contain a table. Please add your data as a "
            "table (Insert > Table in Word) with column headers in the first row."
        )

    # Assume the largest table in the document is the real data table.
    table = max(document.tables, key=lambda t: len(t.rows))

    rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
    header, *data_rows = rows
    header = _dedupe_headers(header)
    df = pd.DataFrame(data_rows, columns=header)
    return df


def _dedupe_headers(headers):
    seen = {}
    result = []
    for h in headers:
        h = h.strip() or 'Column'
        if h in seen:
            seen[h] += 1
            result.append(f'{h} ({seen[h]})')
        else:
            seen[h] = 0
            result.append(h)
    return result


def _clean_dataframe(df):
    df.columns = [str(c).strip() for c in df.columns]
    df = df.dropna(axis=1, how='all')
    df = df.dropna(axis=0, how='all')
    df = df.loc[:, ~df.columns.str.match(r'^Unnamed')]

    for col in df.columns:
        # pandas 3.x uses StringDtype (str) instead of object for text columns;
        # is_string_dtype catches both the old object dtype and the new StringDtype.
        if pd.api.types.is_string_dtype(df[col]):
            df[col] = df[col].astype(str).str.strip()
            df[col] = df[col].replace({'nan': None, 'None': None, '': None})
            numeric_attempt = _try_numeric(df[col])
            if numeric_attempt is not None:
                df[col] = numeric_attempt

    df = df.reset_index(drop=True)
    return df


def _try_numeric(series):
    """If a text column is actually numbers with currency symbols / commas, convert it."""
    cleaned = series.astype(str).str.replace(r'[,$£€%\s]', '', regex=True)
    converted = pd.to_numeric(cleaned, errors='coerce')
    non_null_ratio = converted.notna().sum() / max(len(series.dropna()), 1)
    if non_null_ratio >= 0.8:
        return converted
    return None


# ---------------------------------------------------------------------
# 2. Guessing which column plays which role
# ---------------------------------------------------------------------

KEYWORDS = {
    'value': ['revenue', 'sales', 'amount', 'total', 'price', 'income', 'earning', 'value', 'profit'],
    'date': ['date', 'month', 'period', 'order date', 'time', 'year'],
    'region': ['region', 'state', 'country', 'location', 'territory', 'area', 'city', 'market'],
    'product': ['product', 'item', 'sku', 'category', 'service', 'department', 'segment'],
    'quantity': ['qty', 'quantity', 'units', 'unit', 'count', 'orders'],
    'customer': ['customer', 'client', 'account', 'buyer', 'company'],
}


def _score_columns(df, keywords):
    scored = []
    for col in df.columns:
        name = col.lower()
        score = sum(1 for kw in keywords if kw in name)
        if score:
            scored.append((score, col))
    scored.sort(reverse=True)
    return [c for _, c in scored]


def detect_columns(df):
    numeric_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    text_cols = [c for c in df.columns if c not in numeric_cols]

    columns = {}

    # --- value column: the main "money" number the dashboard is built around
    value_candidates = _score_columns(df, KEYWORDS['value'])
    value_candidates = [c for c in value_candidates if c in numeric_cols]
    if not value_candidates:
        # fall back to the numeric column that looks least like an ID/year
        plausible = [c for c in numeric_cols if not _looks_like_identifier(df[c])]
        value_candidates = plausible or numeric_cols
    columns['value'] = value_candidates[0] if value_candidates else None

    # --- date column
    date_candidates = _score_columns(df, KEYWORDS['date'])
    date_col = None
    for c in date_candidates + text_cols:
        parsed = pd.to_datetime(df[c], errors='coerce', format='mixed')
        if parsed.notna().sum() / max(len(df), 1) >= 0.7:
            date_col = c
            break
    columns['date'] = date_col

    remaining_text = [c for c in text_cols if c != date_col]

    # --- region column
    region_candidates = [c for c in _score_columns(df, KEYWORDS['region']) if c in remaining_text]
    columns['region'] = region_candidates[0] if region_candidates else None

    # --- product column
    product_candidates = [c for c in _score_columns(df, KEYWORDS['product']) if c in remaining_text and c != columns['region']]
    if not product_candidates:
        # any other low-cardinality text column is a reasonable guess
        leftover = [c for c in remaining_text if c != columns['region']]
        low_cardinality = [c for c in leftover if df[c].nunique(dropna=True) <= max(len(df) * 0.5, 3)]
        product_candidates = low_cardinality
    columns['product'] = product_candidates[0] if product_candidates else None

    # --- quantity column
    qty_candidates = [c for c in _score_columns(df, KEYWORDS['quantity']) if c in numeric_cols and c != columns['value']]
    columns['quantity'] = qty_candidates[0] if qty_candidates else None

    # --- customer column
    cust_candidates = [c for c in _score_columns(df, KEYWORDS['customer']) if c in remaining_text]
    columns['customer'] = cust_candidates[0] if cust_candidates else None

    return columns


def _looks_like_identifier(series):
    s = series.dropna()
    if s.empty:
        return False
    unique_ratio = s.nunique() / len(s)
    return unique_ratio > 0.95 and len(s) > 5


# ---------------------------------------------------------------------
# 3. Building the dashboard summary (KPIs + chart series + table)
# ---------------------------------------------------------------------

def build_summary(df, columns):
    if not columns.get('value'):
        raise DataAnalysisError(
            "We couldn't find a numeric column to build a dashboard from (like Revenue, "
            "Sales, Amount, or Price). Please make sure your file has at least one column "
            "of numbers."
        )

    value_col = columns['value']
    date_col = columns.get('date')
    region_col = columns.get('region')
    product_col = columns.get('product')
    qty_col = columns.get('quantity')

    values = df[value_col].fillna(0)
    total_value = float(values.sum())
    avg_value = float(values.mean()) if len(values) else 0.0

    kpis = []
    kpis.append({
        'label': _friendly_label(value_col, 'Total Revenue'),
        'value': total_value,
        'format': 'currency',
        'icon': 'dollar',
    })
    kpis.append({
        'label': 'Total Records',
        'value': int(len(df)),
        'format': 'number',
        'icon': 'list',
    })
    kpis.append({
        'label': _friendly_label(value_col, 'Average Value', prefix='Average'),
        'value': avg_value,
        'format': 'currency',
        'icon': 'trend',
    })

    if product_col:
        kpis.append({'label': f'Unique {product_col}', 'value': int(df[product_col].nunique()), 'format': 'number', 'icon': 'box'})
    elif region_col:
        kpis.append({'label': f'Unique {region_col}', 'value': int(df[region_col].nunique()), 'format': 'number', 'icon': 'globe'})
    elif columns.get('customer'):
        kpis.append({'label': f'Unique {columns["customer"]}', 'value': int(df[columns['customer']].nunique()), 'format': 'number', 'icon': 'user'})
    else:
        kpis.append({'label': 'Columns Detected', 'value': int(df.shape[1]), 'format': 'number', 'icon': 'grid'})

    # --- Revenue trend (line chart) ---------------------------------
    revenue_trend = {'available': False, 'labels': [], 'values': []}
    growth_pct = None
    if date_col:
        temp = df[[date_col, value_col]].copy()
        temp[date_col] = pd.to_datetime(temp[date_col], errors='coerce', format='mixed')
        temp = temp.dropna(subset=[date_col])
        if not temp.empty:
            temp['period'] = temp[date_col].dt.to_period('M')
            grouped = temp.groupby('period')[value_col].sum().sort_index()
            if len(grouped) >= 1:
                revenue_trend = {
                    'available': True,
                    'labels': [str(p) for p in grouped.index],
                    'values': [round(float(v), 2) for v in grouped.values],
                }
                if len(grouped) >= 2 and grouped.values[-2] != 0:
                    growth_pct = round(((grouped.values[-1] - grouped.values[-2]) / abs(grouped.values[-2])) * 100, 1)

    if growth_pct is not None:
        kpis[0]['delta'] = growth_pct
        kpis[0]['delta_label'] = 'vs previous period'

    # --- Category / product donut chart ------------------------------
    donut = {'available': False, 'labels': [], 'values': []}
    breakdown_col = product_col or region_col
    if breakdown_col:
        grouped = df.groupby(breakdown_col)[value_col].sum().sort_values(ascending=False)
        top = grouped.head(6)
        other_sum = grouped.iloc[6:].sum()
        labels = [str(x) for x in top.index.tolist()]
        vals = [round(float(v), 2) for v in top.values.tolist()]
        if other_sum > 0:
            labels.append('Other')
            vals.append(round(float(other_sum), 2))
        donut = {'available': True, 'labels': labels, 'values': vals, 'field': breakdown_col}

    # --- Region bar chart ---------------------------------------------
    region_bar = {'available': False, 'labels': [], 'values': []}
    if region_col:
        grouped = df.groupby(region_col)[value_col].sum().sort_values(ascending=False).head(10)
        region_bar = {
            'available': True,
            'labels': [str(x) for x in grouped.index.tolist()],
            'values': [round(float(v), 2) for v in grouped.values.tolist()],
            'field': region_col,
        }

    # --- Top products table --------------------------------------------
    top_table = {'available': False, 'rows': [], 'field': None}
    if product_col:
        agg = {value_col: 'sum'}
        if qty_col:
            agg[qty_col] = 'sum'
        grouped = df.groupby(product_col).agg(agg).sort_values(value_col, ascending=False).head(10)
        grand_total = total_value or 1
        rows = []
        for name, row in grouped.iterrows():
            rows.append({
                'name': str(name),
                'value': round(float(row[value_col]), 2),
                'quantity': int(row[qty_col]) if qty_col else None,
                'share': round(float(row[value_col]) / grand_total * 100, 1),
            })
        top_table = {'available': True, 'rows': rows, 'field': product_col, 'has_quantity': bool(qty_col)}

    return {
        'kpis': kpis,
        'revenue_trend': revenue_trend,
        'donut': donut,
        'region_bar': region_bar,
        'top_table': top_table,
        'value_label': _friendly_label(value_col, 'Value'),
    }


def _friendly_label(column_name, fallback, prefix=None):
    name = column_name.strip()
    if prefix:
        return f'{prefix} {name}'
    return name if name else fallback


# ---------------------------------------------------------------------
# 4. A capped sample of raw rows, for the AI chatbot's grounding context
# ---------------------------------------------------------------------

def dataframe_to_capped_records(df, max_rows=500):
    trimmed = df.head(max_rows).copy()
    for col in trimmed.columns:
        if pd.api.types.is_datetime64_any_dtype(trimmed[col]):
            trimmed[col] = trimmed[col].astype(str)
    return trimmed.where(pd.notna(trimmed), None).to_dict(orient='records')
