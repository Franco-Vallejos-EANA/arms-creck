import numpy as np
import pandas as pd
import datetime
import json
import re
from typing import List, Tuple, Optional


def dataframe_to_sp_tuples(df, column_types):
    df_copy = df.reindex(columns=column_types.keys()).copy()
    tuples = []

    for _, row in df_copy.replace({np.nan: None}).iterrows():
        tuple_data = []

        for col, sql_type in column_types.items():
            value = row[col]
            if value is None or value == '':
                tuple_data.append(None)
                continue

            try:
                sql_type_lower = sql_type.lower()

                if 'int' in sql_type_lower:
                    tuple_data.append(int(value))

                elif 'char' in sql_type_lower or 'text' in sql_type_lower:
                    # Forzar string explícitamente
                    max_len = int(sql_type.split('(')[1].split(')')[0]) if '(' in sql_type else None
                    val = str(value).strip() if not isinstance(value, str) else value.strip()
                    if val.lower() in ['nan', 'none', 'null']:
                        tuple_data.append(None)
                    else:
                        tuple_data.append(val[:max_len] if max_len else val)

                elif 'date' in sql_type_lower or 'time' in sql_type_lower:
                    if isinstance(value, (datetime.datetime, np.datetime64)):
                        tuple_data.append(pd.to_datetime(value).to_pydatetime())
                    elif isinstance(value, str):
                        tuple_data.append(pd.to_datetime(value).to_pydatetime())
                    else:
                        tuple_data.append(value)

                elif 'float' in sql_type_lower or 'decimal' in sql_type_lower:
                    tuple_data.append(float(value))

                else:
                    tuple_data.append(str(value))  # fallback

            except Exception as e:
                raise ValueError(
                    f"Error convirtiendo valor '{value}' ({type(value)}) "
                    f"a tipo SQL '{sql_type}' para columna '{col}': {str(e)}"
                )

        tuples.append(tuple(tuple_data))

    return tuples


def is_empty(value):
    """Verifica si un valor escalar está vacío (NaN, None, o string vacío)."""
    try:
        return pd.isna(value)  # Mejor que np.isnan (maneja más casos)
    except (TypeError, ValueError):
        return not bool(value)  # Convierte a booleano para cadenas vacías, listas, etc.
    
def limpiar_nan(df: pd.DataFrame) -> pd.DataFrame:
    df_copy = df.copy().replace({np.nan: None})  # numpy NaN
    df_copy = df_copy.where(pd.notnull(df_copy), None)  # pandas NaT
    df_copy = df_copy.map(lambda x: None if str(x).lower() == "nan" else x)  # string "nan"
    df_copy["index_cronos"]=df_copy["index_cronos"].astype(pd.Int64Dtype())
    return df_copy

def separar_duplicados(
    df: pd.DataFrame,
    keys: List[str],
    keep: str = "first",
    inplace: bool = False,
    sort_by: Optional[List[str]] = None
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Separa duplicados según las columnas de `keys`.

    Parámetros
    ----------
    df : pd.DataFrame
        DataFrame de entrada.
    keys : list[str]
        Columnas que definen el “índice lógico” para detectar duplicados.
    keep : {'first', 'last', False}, por defecto 'first'
        Qué instancia conservar:
        - 'first' conserva la primera y marca las siguientes como duplicadas.
        - 'last' conserva la última y marca las anteriores como duplicadas.
        - False marca *todas* las filas de grupos duplicados como duplicadas (no conserva ninguna).
    inplace : bool, por defecto False
        Si True, elimina los duplicados del `df` original. En cualquier caso,
        la función retorna (df_sin_duplicados, df_duplicados).
    sort_by : list[str] | None
        Si se especifica, ordena el DataFrame por estas columnas *antes* de decidir cuál conservar.
        Útil para “mantener la más reciente” (e.g., sort_by=['fecha'] con keep='last').

    Retorna
    -------
    (df_limpio, df_duplicados) : Tuple[pd.DataFrame, pd.DataFrame]
        df_limpio: un registro por cada combinación en `keys` (según `keep`).
        df_duplicados: todas las filas removidas del conjunto original.
    """
    if not all(k in df.columns for k in keys):
        faltantes = [k for k in keys if k not in df.columns]
        raise KeyError(f"Las columnas no existen en el DataFrame: {faltantes}")

    # Opcionalmente ordenamos para controlar cuál fila se considera "primera" o "última"
    if sort_by is not None:
        df_to_work = df.sort_values(sort_by, kind="stable")
    else:
        # Copia liviana para no sorprender con vistas; evitamos modificar orden original
        df_to_work = df.copy()

    # Marcar duplicados según las llaves
    dup_mask = df_to_work.duplicated(subset=keys, keep=keep)

    # Duplicados = los que se repiten y serán removidos del original
    df_duplicados = df_to_work.loc[dup_mask].copy()

    # DataFrame limpio = quitando duplicados
    if keep is False:
        # Si keep=False, todas las filas de grupos duplicados quedan en df_duplicados;
        # el "limpio" solo incluye grupos únicos (apariciones únicas).
        # Para lograrlo, tomamos las combinaciones únicas en keys que aparecen una sola vez.
        counts = df_to_work.groupby(keys, dropna=False).size()
        uniques_keys = counts[counts == 1].index
        # Filtramos filas cuyas claves aparecen exactamente una vez
        idx_unique = df_to_work.set_index(keys, drop=False).index.isin(uniques_keys)
        df_limpio = df_to_work.loc[idx_unique].copy()
    else:
        df_limpio = df_to_work.loc[~dup_mask].copy()

    if inplace:
        # Reemplazar el contenido del df original por df_limpio (mismos índices/orden no garantizados)
        df.drop(df.index, inplace=True)
        df_limpio.index = range(len(df_limpio))  # opcional: reindexar
        df[:] = df_limpio  # reasignamos columnas (si estructuras compatibles)
        # Si la asignación por columnas no se ajusta (p.ej. nuevas columnas),
        # usa: df.__init__(df_limpio)  # re‑inicializa el DataFrame

    return df_limpio, df_duplicados

def add_json_column(df, column_name = "raw_json"):
    """
    Agrega una columna 'raw_atm' que contiene un JSON con todos los datos de la fila
    
    Args:
        df: DataFrame con los datos de duplicados
        
    Returns:
        DataFrame con la columna adicional 'raw_atm'
    """
    # Crear copia para no modificar el original
    df_dup = df.copy()
    
    # Convertir cada fila a diccionario y luego a JSON
    df_dup[column_name] = df_dup.apply(
    lambda row: json.dumps(row.to_dict(), ensure_ascii=False, default=str),
    axis=1
)

    
    return df_dup


def filter_rows(df, pk_columns, data_columns):
    """
    Filtra filas que tienen valores en las columnas de datos (no solo en PK)
    
    Args:
        df: DataFrame con los datos
        pk_columns: Lista de columnas que son primary key
        data_columns: Lista de columnas que contienen los datos
        
    Returns:
        DataFrame filtrado
    """
    # Hacer una copia para no modificar el original
    columns = pk_columns + data_columns
    columns_aux = []
    for column  in columns:
        if column in df and column not in columns_aux:
            columns_aux.append(column)

    data_columns_match = list(set(columns_aux) - set(pk_columns))
    df_filtered = df[columns_aux].copy()
    
    # Filtrar filas donde al menos una columna de datos no es nula/vacía
    mask = df_filtered[data_columns_match].notna().any(axis=1)
    return df_filtered[mask]


def hhmm_to_time(hhmm):
    if pd.isna(hhmm) or str(hhmm).strip() == '':
        return pd.NaT
    hhmm = str(hhmm).zfill(4)  # Asegura 4 dígitos (rellena con 0s a la izquierda)
    try:
        hour = int(hhmm[:2])
        minute = int(hhmm[2:])
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return datetime.time(hour=hour, minute=minute)
        return pd.NaT
    except (ValueError, IndexError):
        return pd.NaT
    
def to_wp_datetime(series):
    return (
        series.astype(str)
        .str.replace(r'\\x[0-9A-Fa-f]{2}', '', regex=True)  # quita literales tipo \x03
        .str.replace(r'[\x00-\x1F\x7F]', '', regex=True)    # quita caracteres de control reales
        .str.replace(':', '', regex=False)                  # quita separador de hora
        .str.replace(r'\.0+$', '', regex=True)              # quita .0 de floats
        .str.extract(r'(\d{3,4})')[0]                       # extrae solo números de 3 o 4 dígitos
        .str.zfill(4)                                       # asegura HHMM
        .pipe(lambda s: pd.to_datetime(s, format='%H%M', errors='coerce'))
    )


def limpiar_numero(x):
    if re.fullmatch(r'\d+(\.\d+)?', str(x)):
        return str(x).replace('.', '').replace(',', '')
    return x
