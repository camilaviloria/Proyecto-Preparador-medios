import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import os
import subprocess
import json
import ctypes
import sys
import time
import shutil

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

def obtener_letra_por_disco(num_disco):
    """Busca la letra de la unidad asociada al disco físico."""
    time.sleep(1)
    try:
        comando = f'powershell -Command "Get-Partition -DiskNumber {num_disco} | Where-Object DriveLetter | Select-Object -ExpandProperty DriveLetter"'
        letra = subprocess.check_output(comando, shell=True, text=True).strip()
        if letra:
            return letra[0].upper()
    except:
        pass
    return None

def extraer_iso_7z(ruta_iso, letra_destino):
    """Extrae la ISO usando 7-Zip."""
    print(f"\n[!] Extrayendo {ruta_iso} a {letra_destino}: con 7-Zip...")
    ruta_7z = r"C:\Program Files\7-Zip\7z.exe"
    
    if not os.path.exists(ruta_7z):
        print("[ERROR] No se encontró 7-Zip.")
        return False

    comando = [ruta_7z, "x", ruta_iso, f"-o{letra_destino}:\\", "-y"]
    try:
        resultado = subprocess.run(comando, capture_output=True, text=True)
        return resultado.returncode == 0
    except Exception as e:
        print(f"[ERROR] Falló la extracción: {e}")
        return False

# ==========================================
# INTERFAZ GRÁFICA (GUI)
# ==========================================

class PreparadorUSBApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Preparador USB - Versión Final")
        self.root.geometry("700x600")
        self.ruta_iso = ""
        self.discos = []
        self.crear_widgets()
        self.cargar_discos()

    def crear_widgets(self):
        # 1. Selección de Imagen
        frame_iso = tk.LabelFrame(self.root, text="1. Selección de Imagen", padx=10, pady=10)
        frame_iso.pack(fill="x", padx=10, pady=5)
        self.lbl_iso = tk.Label(frame_iso, text="Ninguna imagen seleccionada", fg="gray")
        self.lbl_iso.pack(side="left", padx=5)
        tk.Button(frame_iso, text="Buscar ISO...", command=self.seleccionar_iso).pack(side="right")

        # 2. Selección de USB
        frame_discos = tk.LabelFrame(self.root, text="2. Selección de USB", padx=10, pady=10)
        frame_discos.pack(fill="x", padx=10, pady=5)
        self.combo_discos = ttk.Combobox(frame_discos, state="readonly", width=60)
        self.combo_discos.pack(side="left", padx=5)
        tk.Button(frame_discos, text="Refrescar", command=self.cargar_discos).pack(side="right")

        # 3. Opciones de Preparación
        frame_opciones = tk.LabelFrame(self.root, text="3. Opciones de Preparación", padx=10, pady=10)
        frame_opciones.pack(fill="x", padx=10, pady=5)
        
        tk.Label(frame_opciones, text="Partición:").grid(row=0, column=0, sticky="w", pady=5)
        self.combo_particion = ttk.Combobox(frame_opciones, values=["MBR", "GPT"], state="readonly")
        self.combo_particion.current(1)
        self.combo_particion.grid(row=0, column=1, sticky="w", padx=5)

        tk.Label(frame_opciones, text="Arranque:").grid(row=1, column=0, sticky="w", pady=5)
        self.combo_arranque = ttk.Combobox(frame_opciones, values=["BIOS (Legacy)", "UEFI"], state="readonly")
        self.combo_arranque.current(1)
        self.combo_arranque.grid(row=1, column=1, sticky="w", padx=5)

        tk.Label(frame_opciones, text="Sistema de Archivos:").grid(row=2, column=0, sticky="w", pady=5)
        self.combo_fs = ttk.Combobox(frame_opciones, values=["FAT32", "NTFS"], state="readonly")
        self.combo_fs.current(0)
        self.combo_fs.grid(row=2, column=1, sticky="w", padx=5)

        tk.Label(frame_opciones, text="Etiqueta:").grid(row=3, column=0, sticky="w", pady=5)
        self.entry_etiqueta = tk.Entry(frame_opciones)
        self.entry_etiqueta.insert(0, "USB_BOOT")
        self.entry_etiqueta.grid(row=3, column=1, sticky="w", padx=5)

        tk.Label(frame_opciones, text="Tamaño Clúster (bytes):").grid(row=4, column=0, sticky="w", pady=5)
        self.entry_cluster = tk.Entry(frame_opciones)
        self.entry_cluster.insert(0, "4096")
        self.entry_cluster.grid(row=4, column=1, sticky="w", padx=5)

        self.var_rapido = tk.BooleanVar(value=True)
        tk.Checkbutton(frame_opciones, text="Formato rápido", variable=self.var_rapido).grid(row=5, column=0, columnspan=2, sticky="w", pady=5)

        # 4. Acción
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
        if not self.ruta_iso or not self.combo_discos.get():
            messagebox.showerror("Error", "Selecciona una ISO y un disco.")
            return

        num_disco = self.combo_discos.get().split("#")[1].split(":")[0].strip()
        
        for d in self.discos:
            if str(d['Number']) == num_disco and (d.get("IsSystem") or d.get("IsBoot")):
                messagebox.showerror("Peligro", "¡Es el disco del sistema!")
                return

        etiqueta = self.entry_etiqueta.get()
        fs = self.combo_fs.get()
        rapido = "/Q" if self.var_rapido.get() else ""
        
        if not messagebox.askyesno("Confirmar", f"¿Preparar Disco #{num_disco}?\n¡Se borrarán TODOS los datos!"):
            return

        try:
            self.lbl_estado.config(text="Buscando letra de la USB...", fg="orange")
            self.root.update()

            # 1. Buscar la letra actual de la USB
            letra = obtener_letra_por_disco(num_disco)
            if not letra:
                raise Exception("No se encontró la letra de la USB. Asegúrate de que esté formateada y visible en 'Este equipo'.")

            self.lbl_estado.config(text=f"Formateando {letra}:...", fg="orange")
            self.root.update()

            # 2. Formatear usando el comando nativo de Windows
            comando_format = f'format {letra}: /FS:{fs} /V:{etiqueta} {rapido} /Y'
            subprocess.run(comando_format, shell=True, capture_output=True, text=True)
            
            time.sleep(2)

            # 3. Extraer la ISO con 7-Zip
            self.lbl_estado.config(text=f"Extrayendo a {letra}:...", fg="orange")
            self.root.update()
            exito = extraer_iso_7z(self.ruta_iso, letra)
            
            if exito:
                self.progress['value'] = 100
                self.lbl_estado.config(text="¡USB preparada y verificada!", fg="green")
                messagebox.showinfo("Éxito", "¡USB lista para arrancar!")
            else:
                raise Exception("Error en el proceso.")
                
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