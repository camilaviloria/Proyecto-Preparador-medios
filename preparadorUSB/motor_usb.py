import os
import subprocess
import json
import ctypes
import sys
import shutil

# ==========================================
# 1. VALIDACIONES BÁSICAS Y SEGURIDAD
# ==========================================

def es_administrador():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except:
        return False

def ejecutar_diskpart(script):
    """Ejecuta comandos de diskpart."""
    with open("temp_dp.txt", "w") as f:
        f.write(script)
    resultado = subprocess.run(["diskpart", "/s", "temp_dp.txt"], capture_output=True, text=True, encoding='cp850')
    os.remove("temp_dp.txt")
    return resultado

# ==========================================
# 2. LECTURA DE IMÁGENES (ISO)
# ==========================================

def analizar_imagen(ruta_iso):
    """Lee el archivo ISO y devuelve su nombre y tamaño en GB."""
    if not os.path.exists(ruta_iso):
        print("[ERROR] La imagen no existe en la ruta especificada.")
        return None
    
    tamaño_bytes = os.path.getsize(ruta_iso)
    tamaño_gb = round(tamaño_bytes / (1024**3), 2)
    nombre = os.path.basename(ruta_iso)
    
    print(f"\n[INFO] Imagen seleccionada: {nombre}")
    print(f"       Tamaño: {tamaño_gb} GB")
    return {"ruta": ruta_iso, "nombre": nombre, "tamaño_gb": tamaño_gb}

# ==========================================
# 3. GESTIÓN DE DISCOS (USANDO POWERSHELL)
# ==========================================

def obtener_discos_powershell():
    """Lista los discos conectados."""
    comando = 'powershell -Command "Get-Disk | Select-Object Number, FriendlyName, Size, IsSystem, IsBoot | ConvertTo-Json -Compress"'
    try:
        salida = subprocess.check_output(comando, shell=True, text=True).strip()
        if not salida: return []
        datos = json.loads(salida)
        return [datos] if isinstance(datos, dict) else datos
    except Exception as e:
        print(f"[ERROR] No se pudieron consultar los discos: {e}")
        return []

def validar_capacidad(tamaño_iso_gb, numero_disco):
    """Verifica si la USB tiene espacio suficiente para la ISO."""
    discos = obtener_discos_powershell()
    for d in discos:
        if str(d.get("Number")) == str(numero_disco):
            tamaño_disco_gb = round(int(d.get("Size", 0)) / (1024**3), 2)
            print(f"\n[INFO] Capacidad del disco #{numero_disco}: {tamaño_disco_gb} GB")
            
            if tamaño_disco_gb < tamaño_iso_gb:
                print(f"[ERROR] Capacidad insuficiente. La ISO pesa {tamaño_iso_gb} GB y la USB solo {tamaño_disco_gb} GB.")
                return False
            return True
    print("[ERROR] No se encontró el disco seleccionado.")
    return False

# ==========================================
# 4. PREPARACIÓN DE LA USB (FORMATO Y COPIA)
# ==========================================

def preparar_usb(numero_disco, sistema_archivos, etiqueta):
    """Formatea el disco con el sistema de archivos elegido."""
    script = f"""
select disk {numero_disco}
clean
create partition primary
format fs={sistema_archivos} quick label="{etiqueta}"
assign
exit
"""
    print(f"\n[!] Formateando Disco #{numero_disco} en formato {sistema_archivos.upper()}...")
    resultado = ejecutar_diskpart(script)
    if "correctamente" in resultado.stdout.lower() or "successfully" in resultado.stdout.lower():
        print("[OK] Formateo completado.")
        return True
    else:
        print("[ERROR] Falló el formateo.")
        print(resultado.stdout)
        return False

def copiar_archivos(origen_iso, letra_unidad):
    """Copia el archivo ISO a la USB (copia simple para la Fase 1)."""
    print(f"\n[!] Copiando {origen_iso} a la unidad {letra_unidad}:...")
    destino = f"{letra_unidad}:\\imagen_original.iso"
    try:
        shutil.copy(origen_iso, destino)
        print("[OK] Copia completada.")
        return True
    except Exception as e:
        print(f"[ERROR] Falló la copia: {e}")
        return False

# ==========================================
# 5. FLUJO PRINCIPAL (MENÚ DE PRUEBA)
# ==========================================

def main():
    print("=== FASE 1: MOTOR LÓGICO DEL PREPARADOR DE USBs ===")
    
    if not es_administrador():
        print("[ERROR] Se necesitan permisos de Administrador.")
        sys.exit(1)

    # 1. Pedir la ISO
    ruta_iso = input("Ingresa la ruta completa del archivo ISO (ej: C:\\Users\\camila13\\OneDrive\\Desktop\\Proyecto-Preparador-medios\\preparadorUSB\\imagenes_prueba\\prueba.iso): ").strip('"')
    info_iso = analizar_imagen(ruta_iso)
    if not info_iso: return

    # 2. Listar discos
    print("\n--- Discos disponibles ---")
    discos = obtener_discos_powershell()
    for d in discos:
        es_sistema = d.get("IsSystem") or d.get("IsBoot")
        advertencia = " [PELIGRO: DISCO DEL SISTEMA]" if es_sistema else ""
        print(f"Disco #{d['Number']}: {d['FriendlyName']}{advertencia}")
        print(f"   Tamaño: {round(int(d['Size']) / (1024**3), 2)} GB")

    # 3. Pedir disco
    num_disco = input("\nIngresa el NÚMERO de disco de tu USB: ").strip()
    if not validar_capacidad(info_iso['tamaño_gb'], num_disco):
        return

    # 4. Pedir sistema de archivos (Requisito 6: mínimo 2)
    print("\n--- Sistemas de archivos disponibles ---")
    print("1. FAT32 (Recomendado para UEFI)")
    print("2. NTFS (Para Windows)")
    print("3. exFAT (Para archivos grandes)")
    opcion_fs = input("Elige una opción (1-3): ").strip()
    
    fs_map = {"1": "fat32", "2": "ntfs", "3": "exfat"}
    sistema_archivos = fs_map.get(opcion_fs, "fat32")

    etiqueta = input("Ingresa la etiqueta de la USB (ej: USB_BOOT): ").strip() or "USB_BOOT"

    # 5. Confirmar y preparar
    confirmacion = input(f"\n¿Seguro que quieres formatear el Disco #{num_disco} en {sistema_archivos.upper()} y copiar la ISO? (SI/NO): ")
    if confirmacion.upper() == "SI":
        if preparar_usb(num_disco, sistema_archivos, etiqueta):
            # Preguntar por la letra de la unidad para copiar
            letra = input("Ingresa la letra de la unidad USB (ej: D): ").strip().upper()
            copiar_archivos(info_iso['ruta'], letra)
    else:
        print("Operación cancelada.")

if __name__ == "__main__":
    main()