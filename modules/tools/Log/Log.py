import os
import progressbar
from ..FileManager.fileManager import open_file
from datetime import datetime

DEFAULT_DIR = r'\log'

class Log:
    _instance = None  # Variable de clase para almacenar la única instancia
    _initialized = False  # Control para evitar reinicialización

    def __new__(cls, dir: str = DEFAULT_DIR, console: bool = False):
        """Implementación del patrón Singleton"""
        if cls._instance is None:
            cls._instance = super(Log, cls).__new__(cls)
        return cls._instance

    def __init__(self, dir: str = DEFAULT_DIR, console: bool = False):
        """Inicialización controlada para Singleton"""
        if Log._initialized:
            return
            
        self.dir = os.path.abspath(dir)  # Ruta absoluta
        self.console = console
        self.path = None  # Se establecerá en create_log_file
        self.b = None  # Inicializar la barra de progreso como None
        self.create_log_file()
        Log._initialized = True

    @classmethod
    def get_log_path(cls):
        """Método de clase para acceder a la ruta de logs desde cualquier parte"""
        if cls._instance is None:
            raise RuntimeError("Logger no ha sido inicializado")
        return cls._instance.path

    def create_log_file(self):
        """Crea el archivo de log si no existe"""
        if not os.path.exists(self.dir):
            os.makedirs(self.dir)
        
        log_name = datetime.now().strftime("%Y-%m-%d_%H-%M-%S") + ".log"
        self.path = os.path.join(self.dir, log_name)
        
        try:
            open_file(self.path, "a").close()
        except Exception as e:
            raise RuntimeError(f"No se pudo crear el archivo de log: {e}")

    def add_entry(self, message: str, verbose: bool = False):
        """
        Añade una entrada al log con marca de tiempo
        
        Args:
            message: Mensaje a registrar
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] {message}\n"
        
        try:
            with open_file(self.path, "a") as f:
                f.write(log_entry)
            
            if self.console or verbose:
                # Si hay una barra de progreso activa, la terminamos antes de imprimir
                if self.b is not None:
                    self.finish_progressbar()
                print(log_entry.strip())
        
        except Exception as e:
            raise RuntimeError(f"Error al escribir en el log: {e}")
    
    def init_progressbar(self, len=100):
        if not self.console:
            return
        self._last_maxval = len
        if self.b is not None:
            self.finish_progressbar()
        self.b = progressbar.ProgressBar(
            maxval=len,
            widgets=[progressbar.Percentage(), progressbar.Bar()],
            finish=None   
        )
        self.b.start()

    def update_progressbar(self, pos):
        if not self.console:
            return
        if self.b is None:
            self.init_progressbar(self._last_maxval)  # restaurar maxval original
        self.b.update(pos)


    def finish_progressbar(self):
        """Finaliza y limpia la barra de progreso"""
        if not self.console:
            return
        if self.b is not None:
            self.b.finish()
            self.b = None 
    
    def get_progressbar_maxval(self):
        if self.b is None:
            return 0
        return self.b.maxval