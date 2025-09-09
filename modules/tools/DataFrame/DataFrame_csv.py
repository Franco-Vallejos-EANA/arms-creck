import os
import pandas as pd
from datetime import datetime

def guardar_df_csv(df, nombre_archivo, ruta='', separador=',', decimal='.', 
                   codificacion='utf-8', indice=False, verbose=True):
    """
    Guarda un DataFrame en un archivo CSV con opciones configurables.
    
    Parámetros:
    -----------
    df : pandas.DataFrame
        DataFrame a guardar
    nombre_archivo : str
        Nombre del archivo (sin extensión o con .csv)
    ruta : str, opcional
        Carpeta de destino (por defecto directorio actual)
    separador : str, opcional
        Carácter separador de columnas (por defecto ',')
    decimal : str, opcional
        Carácter decimal (por defecto '.')
    codificacion : str, opcional
        Codificación del archivo (por defecto 'utf-8')
    indice : bool, opcional
        Si se guarda el índice (por defecto False)
    verbose : bool, opcional
        Si muestra mensajes de progreso (por defecto True)
    
    Retorna:
    --------
    str : Ruta completa del archivo guardado o None si hubo error
    """
    try:
        if not nombre_archivo.lower().endswith('.csv'):
            nombre_archivo += '.csv'
        ruta_completa = os.path.join(ruta, nombre_archivo)
        os.makedirs(os.path.dirname(ruta_completa), exist_ok=True)
        df.to_csv(ruta_completa, sep=separador, decimal=decimal, 
                 encoding=codificacion, index=indice)
        
        if verbose:
            print(f"DataFrame guardado exitosamente en: {ruta_completa}")
            print(f"Registros guardados: {len(df):,}")
            print(f"Última modificación: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        return ruta_completa
    
    except Exception as e:
        print(f"Error al guardar el archivo: {str(e)}")
        raise e
    
def cargar_csv_df(nombre_archivo, ruta='', separador=',', decimal='.', 
                 codificacion='utf-8', manejo_fechas=True, verbose=True):
    """
    Carga un archivo CSV como DataFrame con opciones configurables.
    
    Parámetros:
    -----------
    nombre_archivo : str
        Nombre del archivo (con o sin extensión .csv)
    ruta : str, opcional
        Carpeta donde se encuentra el archivo
    separador : str, opcional
        Carácter separador de columnas
    decimal : str, opcional
        Carácter decimal
    codificacion : str, opcional
        Codificación del archivo
    manejo_fechas : bool, opcional
        Si convierte columnas con fechas automáticamente
    verbose : bool, opcional
        Si muestra mensajes de progreso
    
    Retorna:
    --------
    pandas.DataFrame or None : DataFrame cargado o None si hubo error
    """
    try:
        if not nombre_archivo.lower().endswith('.csv'):
            nombre_archivo += '.csv'
        ruta_completa = os.path.join(ruta, nombre_archivo)
        parse_dates = manejo_fechas
        df = pd.read_csv(ruta_completa, sep=separador, decimal=decimal,
                        encoding=codificacion, parse_dates=parse_dates, low_memory=False)
        return df
    
    except FileNotFoundError as e:
        print(f"Error: El archivo {nombre_archivo} no existe en la ruta {ruta}")
        raise e
    except Exception as e:
        print(f"Error al cargar el archivo: {str(e)}")
        raise e
