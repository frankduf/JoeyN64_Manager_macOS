#!/usr/bin/env python3
"""
JoeyN64 Staged Write System
Résout le problème d'ordre FAT de macOS en implémentant un système de staged write
qui mime le comportement de Windows (création d'entrée FAT AVANT l'écriture des données)
"""

import os
import sys
import time
import shutil
import threading
import logging
from pathlib import Path
from datetime import datetime
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import struct

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - [STAGED] %(levelname)s - %(message)s'
)

class FATEntry:
    """Représentation d'une entrée FAT32"""
    def __init__(self, filename, size, cluster_start=0):
        self.filename = filename[:11].ljust(11)  # 8.3 format
        self.size = size
        self.cluster_start = cluster_start
        self.attributes = 0x20  # Archive attribute
        self.created_time = datetime.now()
        
    def to_bytes(self):
        """Convertir l'entrée en bytes FAT32 (32 bytes)"""
        entry = bytearray(32)
        
        # Filename (11 bytes)
        entry[0:11] = self.filename.encode('ascii', errors='replace')
        
        # Attributes (1 byte)
        entry[11] = self.attributes
        
        # Reserved (10 bytes)
        # entry[12:22] = b'\x00' * 10
        
        # Time/Date (simplified - using current time)
        now = self.created_time
        dos_time = ((now.hour << 11) | (now.minute << 5) | (now.second // 2))
        dos_date = (((now.year - 1980) << 9) | (now.month << 5) | now.day)
        
        # Write time (2 bytes)
        struct.pack_into('<H', entry, 22, dos_time)
        # Write date (2 bytes)  
        struct.pack_into('<H', entry, 24, dos_date)
        
        # First cluster (2 bytes high + 2 bytes low)
        struct.pack_into('<H', entry, 20, self.cluster_start >> 16)  # High word
        struct.pack_into('<H', entry, 26, self.cluster_start & 0xFFFF)  # Low word
        
        # File size (4 bytes)
        struct.pack_into('<I', entry, 28, self.size)
        
        return bytes(entry)


class StagedWriteQueue:
    """Queue de gestion des écritures staged"""
    def __init__(self, staging_dir, target_dir):
        self.staging_dir = Path(staging_dir)
        self.target_dir = Path(target_dir)
        self.queue = []
        self.lock = threading.Lock()
        self.staging_dir.mkdir(parents=True, exist_ok=True)
        
    def add_file(self, source_path, target_filename=None):
        """Ajouter un fichier à la queue de staged write"""
        source = Path(source_path)
        if not source.exists():
            logging.error(f"Fichier source introuvable: {source}")
            return False
            
        if target_filename is None:
            target_filename = source.name
            
        # Copier dans staging
        staged_path = self.staging_dir / target_filename
        
        try:
            logging.info(f"[STAGE 1/3] Copie vers staging: {source} → {staged_path}")
            shutil.copy2(source, staged_path)
            
            with self.lock:
                self.queue.append({
                    'staged_path': staged_path,
                    'target_filename': target_filename,
                    'size': staged_path.stat().st_size,
                    'timestamp': time.time()
                })
            
            logging.info(f"✓ Fichier staged: {target_filename} ({staged_path.stat().st_size} bytes)")
            return True
            
        except Exception as e:
            logging.error(f"Erreur lors du staging: {e}")
            return False
    
    def process_queue(self, create_fat_entry_first=True):
        """
        Traiter la queue et écrire vers Joey
        Args:
            create_fat_entry_first: Si True, crée l'entrée FAT AVANT d'écrire (mode Windows)
        """
        with self.lock:
            if not self.queue:
                logging.info("Queue vide, rien à traiter")
                return True
            
            items_to_process = self.queue.copy()
            self.queue.clear()
        
        success_count = 0
        
        for item in items_to_process:
            try:
                staged_path = item['staged_path']
                target_filename = item['target_filename']
                target_path = self.target_dir / target_filename
                
                if create_fat_entry_first:
                    # ÉTAPE 2: Créer l'entrée FAT AVANT d'écrire (comme Windows)
                    logging.info(f"[STAGE 2/3] Pré-création entrée FAT pour: {target_filename}")
                    self._create_fat_entry_placeholder(target_path, item['size'])
                    time.sleep(0.1)  # Petit délai pour que Joey détecte l'entrée
                
                # ÉTAPE 3: Écrire les données
                logging.info(f"[STAGE 3/3] Écriture finale vers Joey: {target_path}")
                shutil.copy2(staged_path, target_path)
                
                # Vérification
                if target_path.exists() and target_path.stat().st_size == item['size']:
                    logging.info(f"✓ Transfert réussi: {target_filename}")
                    success_count += 1
                    
                    # Nettoyer le staging
                    staged_path.unlink()
                else:
                    logging.error(f"✗ Échec vérification: {target_filename}")
                    
            except Exception as e:
                logging.error(f"Erreur lors du traitement de {item['target_filename']}: {e}")
        
        logging.info(f"Queue traitée: {success_count}/{len(items_to_process)} succès")
        return success_count == len(items_to_process)
    
    def _create_fat_entry_placeholder(self, target_path, file_size):
        """
        Créer un placeholder/entrée FAT avant l'écriture réelle
        Ceci force macOS à créer l'entrée FAT en premier
        """
        try:
            # Créer un fichier vide avec la bonne taille
            # Ceci force la création de l'entrée FAT
            with open(target_path, 'wb') as f:
                # Écrire juste l'en-tête pour réserver l'espace
                f.write(b'\x00' * min(512, file_size))  # Écrire au moins un secteur
                if file_size > 512:
                    f.seek(file_size - 1)
                    f.write(b'\x00')  # Marquer la fin du fichier
            
            logging.info(f"  → Placeholder créé ({file_size} bytes)")
            return True
            
        except Exception as e:
            logging.error(f"Erreur création placeholder: {e}")
            return False


class JoeyFileWatcher(FileSystemEventHandler):
    """
    Surveillant de système de fichiers pour intercepter les écritures vers Joey
    et les rediriger vers le système de staged write
    """
    def __init__(self, staged_queue, watch_extensions=None):
        self.staged_queue = staged_queue
        self.watch_extensions = watch_extensions or ['.z64', '.n64', '.v64', '.sav', '.eep', '.sra', '.fla']
        self.processing = set()
        
    def on_created(self, event):
        """Quand un fichier est créé/copié vers Joey"""
        if event.is_directory:
            return
            
        file_path = Path(event.src_path)
        
        # Vérifier l'extension
        if file_path.suffix.lower() not in self.watch_extensions:
            return
        
        # Éviter le double traitement
        if str(file_path) in self.processing:
            return
            
        self.processing.add(str(file_path))
        
        logging.info(f"[WATCHER] Détection nouvelle écriture: {file_path}")
        
        # Attendre que le fichier soit complètement écrit
        self._wait_for_file_complete(file_path)
        
        # TODO: Implémenter interception ici si nécessaire
        # Pour l'instant, on log juste
        
        self.processing.discard(str(file_path))
    
    def _wait_for_file_complete(self, file_path, timeout=5):
        """Attendre que le fichier soit complètement écrit"""
        start_time = time.time()
        last_size = -1
        
        while time.time() - start_time < timeout:
            try:
                current_size = file_path.stat().st_size
                if current_size == last_size and current_size > 0:
                    return True
                last_size = current_size
                time.sleep(0.2)
            except:
                time.sleep(0.2)
        
        return True


class StagedWriteManager:
    """Manager principal pour le système de staged write"""
    def __init__(self, joey_path, staging_dir=None):
        self.joey_path = Path(joey_path)
        
        if staging_dir is None:
            staging_dir = Path.home() / '.joey_manager' / 'staging'
        
        self.staging_dir = Path(staging_dir)
        self.queue = StagedWriteQueue(self.staging_dir, self.joey_path)
        self.observer = None
        self.watcher = None
        
    def start_monitoring(self):
        """Démarrer la surveillance du système de fichiers"""
        if not self.joey_path.exists():
            logging.error(f"Joey path n'existe pas: {self.joey_path}")
            return False
        
        self.watcher = JoeyFileWatcher(self.queue)
        self.observer = Observer()
        self.observer.schedule(self.watcher, str(self.joey_path), recursive=True)
        self.observer.start()
        
        logging.info(f"✓ Surveillance démarrée: {self.joey_path}")
        return True
    
    def stop_monitoring(self):
        """Arrêter la surveillance"""
        if self.observer:
            self.observer.stop()
            self.observer.join()
            logging.info("✓ Surveillance arrêtée")
    
    def staged_transfer(self, source_file, target_filename=None):
        """
        Transférer un fichier via le système staged write
        C'est la méthode principale à utiliser pour tous les transferts
        """
        if not self.joey_path.exists():
            logging.error(f"Joey non monté: {self.joey_path}")
            return False
        
        # Stage 1: Copier en staging
        if not self.queue.add_file(source_file, target_filename):
            return False
        
        # Stage 2 & 3: Traiter la queue (avec pré-création FAT)
        return self.queue.process_queue(create_fat_entry_first=True)
    
    def get_queue_status(self):
        """Obtenir le statut de la queue"""
        with self.queue.lock:
            return {
                'pending': len(self.queue.queue),
                'staging_dir': str(self.staging_dir),
                'joey_path': str(self.joey_path)
            }


def main():
    """Test et démo du système staged write"""
    import argparse
    
    parser = argparse.ArgumentParser(description='JoeyN64 Staged Write System')
    parser.add_argument('command', choices=['transfer', 'monitor', 'status'],
                       help='Commande à exécuter')
    parser.add_argument('--joey', default='/Volumes/JOEYN64',
                       help='Chemin vers le volume Joey')
    parser.add_argument('--file', help='Fichier à transférer')
    parser.add_argument('--staging', help='Répertoire de staging (optionnel)')
    
    args = parser.parse_args()
    
    manager = StagedWriteManager(args.joey, args.staging)
    
    if args.command == 'transfer':
        if not args.file:
            print("✗ Spécifiez un fichier avec --file")
            sys.exit(1)
        
        print(f"Transfert staged de {args.file}...")
        if manager.staged_transfer(args.file):
            print("✓ Transfert réussi!")
        else:
            print("✗ Échec du transfert")
            sys.exit(1)
    
    elif args.command == 'monitor':
        print(f"Démarrage surveillance de {args.joey}...")
        if manager.start_monitoring():
            print("✓ Surveillance active. Ctrl+C pour arrêter.")
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                print("\nArrêt...")
                manager.stop_monitoring()
        else:
            print("✗ Échec démarrage surveillance")
            sys.exit(1)
    
    elif args.command == 'status':
        status = manager.get_queue_status()
        print(f"Staging dir: {status['staging_dir']}")
        print(f"Joey path: {status['joey_path']}")
        print(f"Files en attente: {status['pending']}")


if __name__ == '__main__':
    main()
