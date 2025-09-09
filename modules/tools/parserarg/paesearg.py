import argparse

def parse_arguments():
    """Analiza los argumentos de línea de comandos"""
    parser = argparse.ArgumentParser()
    parser.add_argument(
        '--console', 
        help='Ejecutar en modo consola (logs en pantalla)',
        action='store_true'
    )    
    parser.add_argument(
        '-c', 
        help='Ejecutar en modo consola (logs en pantalla)',
        action='store_true'
    )
    parser.add_argument(
        '--save', 
        help='Guardar dataframe parseado sin indexear con cronos',
        action='store_true'
    )
    parser.add_argument(
        '-s', 
        help='Guardar dataframe parseado sin indexear con cronos',
        action='store_true'
    )
    parser.add_argument(
        '--load', 
        help='Cargar dataframe de archivos csv ya parseados',
        action='store_true'
    )
    parser.add_argument(
        '-l', 
        help='Cargar dataframe de archivos csv ya parseados',
        action='store_true'
    )
    return parser.parse_args()