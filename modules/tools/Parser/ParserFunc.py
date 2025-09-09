import re
from datetime import datetime

def split_and_join_by_list_word(text, keywords):
    """
    Divide un texto cada vez que encuentra una palabra clave de la lista proporcionada.
    
    Args:
        text (str): Texto a dividir
        keywords (list): Lista de palabras clave para usar como separadores
    
    Returns:
        list: Lista de partes del texto dividido, incluyendo las palabras clave
    """
    
    pattern = '|'.join(map(re.escape, sorted(keywords, key=len, reverse=True)))

    # Usamos lookahead para incluir los separadores en el resultado
    parts = re.split(f'({pattern})', text)
    parts = [part.strip() for part in parts if part.strip()]
    result = []
    i = 0
    cant_elemt = len(parts)
    while i<cant_elemt:
        if (i+1) < cant_elemt:
            result.append(parts[i] + parts[i+1])
        i = i + 2
    # Filtramos elementos vacíos y eliminamos espacios en blanco alrededor
    return result

def extract_date_regex(string, regex):
    regex_file_date = re.search(regex, str(string)).group("date").replace(".", "-")
    try:
    # Convertir el string a datetime y luego extraer solo la parte de la fecha
        return datetime.strptime(regex_file_date, "%Y-%m-%d").date()
    except ValueError as e:
        raise ValueError(f"Formato de fecha inválido. Se esperaba 'YYYY-MM-DD', pero se recibió: {regex_file_date}") from e
    