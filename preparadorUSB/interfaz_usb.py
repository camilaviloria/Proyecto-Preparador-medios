import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import os
import subprocess
import json
import ctypes
import sys
import pycdlib
import time

# ==========================================
# LÓGICA DEL MOTOR
# ==========================================

def es_administrador():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except:
        return False

def obtener_discos_powershell():
    comando = 'powershell -Command "Get-Disk | Select-Object Number, FriendlyName, Size, IsSystem, IsBoot | ConvertTo-Json -Compress"'
    try:
        salida = subprocess.check_output(comando, shell=True, text=True).strip()
        if not salida: return []
        datos = json.loads(salida)
        return [datos] if isinstance(datos, dict) else datos
    except:
        return []

def ejecutar_diskpart(script):
    with open("temp_dp.txt", "w") as f:
        f.write(script)
    resultado = subprocess.run(["diskpart", "/s", "temp_dp.txt"], capture_output=True, text=True, encoding='cp850')
    os.remove("temp_dp.txt")
    return resultado

def extraer_iso(ruta_iso, letra_destino):
    """Extrae la ISO ignorando errores de archivos corruptos o nombres largos."""
    try:
        iso = pycdlib.PyCdlib()
        iso.open(ruta_iso)
        
        for dirname, dirlist, filelist in iso.walk(iso_path='/'):
            ruta_local = dirname.lstrip('/').replace('/', '\\')
            ruta_final = os.path.join(f"{letra_destino}:\\", ruta_local)
            
            if not os.path.exists(ruta_final):
                os.makedirs(ruta_final)
            
            for filename in filelist:
                try:
                    iso_file_path = f"{dirname}/{filename}"
                    record = iso.get_record(iso_path=iso_file_path)
                    
                    nombre_crudo = record.file_identifier
                    if callable(nombre_crudo):
                        nombre_crudo = nombre_crudo()
                    
                    if isinstance(nombre_crudo, bytes):
                        nombre_archivo = nombre_crudo.decode('utf-8', errors='ignore').split(';')[0]
                    else:
                        nombre_archivo = str(nombre_crudo).split(';')[0]
                        
                    if nombre_archivo in ['.', '..', '']:
                        continue
                        
                    destino_archivo = os.path.join(ruta_final, nombre_archivo)
                    
                    # Intenta copiar, si falla, lo ignora y sigue
                    with open(destino_archivo, 'wb') as f_out:
                        iso.get_file_from_iso(f_out, iso_path=iso_file_path)
                except Exception:
                    continue # Ignora el archivo y sigue con el siguiente
        
        iso.close()
        return True
    except Exception as e:
        print(f"Error fatal: {e}")
        return False

# ==========================================
# INTERFAZ GRÁFICA (GUI)
# ==========================================

class PreparadorUSBApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Preparador USB - Versión Final")
        self.root.geometry("650x500")
        self.ruta_iso = ""
        self.discos = []
        self.crear_widgets()
        self.cargar_discos()

    def crear_widgets(self):
        frame_iso = tk.LabelFrame(self.root, text="1. Selección de Imagen", padx=10, pady=10)
        frame_iso.pack(fill="x", padx=10, pady=5)
        self.lbl_iso = tk.Label(frame_iso, text="Ninguna imagen seleccionada", fg="gray")
        self.lbl_iso.pack(side="left", padx=5)
        tk.Button(frame_iso, text="Buscar ISO...", command=self.seleccionar_iso).pack(side="right")

        frame_discos = tk.LabelFrame(self.root, text="2. Selección de USB", padx=10, pady=10)
        frame_discos.pack(fill="x", padx=10, pady=5)
        self.combo_discos = ttk.Combobox(frame_discos, state="readonly", width=60)
        self.combo_discos.pack(side="left", padx=5)
        tk.Button(frame_discos, text="Refrescar", command=self.cargar_discos).pack(side="right")

        frame_opciones = tk.LabelFrame(self.root, text="3. Opciones", padx=10, pady=10)
        frame_opciones.pack(fill="x", padx=10, pady=5)
        tk.Label(frame_opciones, text="Sistema de Archivos:").grid(row=0, column=0, sticky="w", pady=5)
        self.combo_fs = ttk.Combobox(frame_opciones, values=["FAT32", "NTFS"], state="readonly")
        self.combo_fs.current(0)
        self.combo_fs.grid(row=0, column=1, sticky="w", padx=5)
        tk.Label(frame_opciones, text="Etiqueta:").grid(row=1, column=0, sticky="w", pady=5)
        self.entry_etiqueta = tk.Entry(frame_opciones)
        self.entry_etiqueta.insert(0, "USB_BOOT")
        self.entry_etiqueta.grid(row=1, column=1, sticky="w", padx=5)

        self.btn_iniciar = tk.Button(self.root, text="INICIAR PREPARACIÓN", bg="#4CAF50", fg="white", font=("Arial", 10, "bold"), command=self.iniciar_proceso)
        self.btn_iniciar.pack(fill="x", padx=10, pady=10)
        
        self.progress = ttk.Progressbar(self.root, orient="horizontal", length=100, mode="determinate")
        self.progress.pack(fill="x", padx=10, pady=5)
        self.lbl_estado = tk.Label(self.root, text="Listo.", fg="blue")
        self.lbl_estado.pack(pady=5)

    def seleccionar_iso(self):
        ruta = filedialog.askopenfilename(title="Seleccionar ISO", filetypes=[("Archivos ISO", "*.iso")])
        if ruta:
            self.ruta_iso = ruta
            tamaño_gb = round(os.path.getsize(ruta) / (1024**3), 2)
            self.lbl_iso.config(text=f"{os.path.basename(ruta)} ({tamaño_gb} GB)", fg="black")

    def cargar_discos(self):
        self.discos = obtener_discos_powershell()
        lista = []
        for d in self.discos:
            es_sistema = d.get("IsSystem") or d.get("IsBoot")
            aviso = " [SISTEMA]" if es_sistema else ""
            tamaño_gb = round(int(d.get("Size", 0)) / (1024**3), 2)
            lista.append(f"Disco #{d['Number']}: {d['FriendlyName']} ({tamaño_gb} GB){aviso}")
        self.combo_discos['values'] = lista
        if lista: self.combo_discos.current(0)

    def iniciar_proceso(self):
        if not self.ruta_iso:
            messagebox.showerror("Error", "Selecciona una ISO.")
            return
        if not self.combo_discos.get():
            messagebox.showerror("Error", "Selecciona un disco.")
            return

        num_disco = self.combo_discos.get().split("#")[1].split(":")[0].strip()
        
        for d in self.discos:
            if str(d['Number']) == num_disco and (d.get("IsSystem") or d.get("IsBoot")):
                messagebox.showerror("Peligro", "¡Es el disco del sistema!")
                return

        if not messagebox.askyesno("Confirmar", f"¿Formatear Disco #{num_disco}?"):
            return

        try:
            self.lbl_estado.config(text="Formateando...", fg="orange")
            self.root.update()
            etiqueta = self.entry_etiqueta.get()
            fs = self.combo_fs.get().lower()
            
            ejecutar_diskpart(f"select disk {num_disco}\nclean\ncreate partition primary\nformat fs={fs} quick label=\"{etiqueta}\"\nassign\nexit")
            time.sleep(2) 
            
            comando_letra = f'powershell -Command "Get-Volume -FileSystemLabel \'{etiqueta}\' | Select-Object -ExpandProperty DriveLetter"'
            letra = subprocess.check_output(comando_letra, shell=True, text=True).strip()
            
            if not letra:
                raise Exception("No se encontró la USB. Revisa el explorador.")
            
            letra = letra[0].upper()
            self.lbl_estado.config(text=f"Extrayendo a {letra}:...", fg="orange")
            self.root.update()

            if extraer_iso(self.ruta_iso, letra):
                self.progress['value'] = 100
                self.lbl_estado.config(text="¡USB preparada!", fg="green")
                messagebox.showinfo("Éxito", "¡USB lista para arrancar!")
            else:
                raise Exception("Error al extraer la ISO.")
                
        except Exception as e:
            self.lbl_estado.config(text="Error.", fg="red")
            messagebox.showerror("Error", f"{str(e)}")

if __name__ == "__main__":
    if not es_administrador():
        root = tk.Tk(); root.withdraw()
        messagebox.showerror("Permisos", "Ejecuta como Administrador.")
        sys.exit(1)
    root = tk.Tk()
    app = PreparadorUSBApp(root)
    root.mainloop()