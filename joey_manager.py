#!/usr/bin/env python3
"""
JoeyN64 Manager for macOS
Middleware pour gérer proprement le JoeyN64 sur macOS en évitant la pollution
des métadonnées Apple et en assurant des transferts de ROM/saves propres.
"""

import os
import sys
import subprocess
import time
import shutil
from pathlib import Path
import json
import logging
from datetime import datetime

# Import du système staged write
try:
    from joey_staged_write import StagedWriteManager
    STAGED_WRITE_AVAILABLE = True
except ImportError:
    STAGED_WRITE_AVAILABLE = False
    logging.warning("Module joey_staged_write non disponible - mode compatibilité")

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.path.expanduser('~/Library/Logs/joey_manager.log')),
        logging.StreamHandler()
    ]
)

class JoeyN64Manager:
    def __init__(self):
        self.config_dir = Path.home() / '.joey_manager'
        self.config_file = self.config_dir / 'config.json'
        self.backup_dir = self.config_dir / 'backups'
        self.temp_dir = self.config_dir / 'temp'
        self.staging_dir = self.config_dir / 'staging'
        
        # Créer les répertoires nécessaires
        self.config_dir.mkdir(exist_ok=True)
        self.backup_dir.mkdir(exist_ok=True)
        self.temp_dir.mkdir(exist_ok=True)
        self.staging_dir.mkdir(exist_ok=True)
        
        self.load_config()
        
        # Initialiser le staged write manager
        self.staged_manager = None
        
    def load_config(self):
        """Charger ou créer la configuration"""
        default_config = {
            'joey_volume_name': 'JOEYN64',
            'auto_clean': True,
            'auto_backup': True,
            'use_staged_write': True,  # NOUVEAU: Utiliser le système staged write
            'blocked_extensions': ['.DS_Store', '.Spotlight-V100', '.Trashes', '.fseventsd'],
            'blocked_prefixes': ['._']
        }
        
        if self.config_file.exists():
            with open(self.config_file, 'r') as f:
                self.config = {**default_config, **json.load(f)}
        else:
            self.config = default_config
            self.save_config()
    
    def save_config(self):
        """Sauvegarder la configuration"""
        with open(self.config_file, 'w') as f:
            json.dump(self.config, f, indent=2)
    
    def find_joey_device(self):
        """Trouver le périphérique JoeyN64 monté"""
        volumes_path = Path('/Volumes')
        
        # Chercher par nom de volume
        joey_path = volumes_path / self.config['joey_volume_name']
        if joey_path.exists():
            return joey_path
        
        # Chercher tous les volumes montés
        for volume in volumes_path.iterdir():
            if volume.is_dir() and not volume.is_symlink():
                # Vérifier si c'est un volume amovible
                try:
                    result = subprocess.run(
                        ['diskutil', 'info', str(volume)],
                        capture_output=True,
                        text=True,
                        check=False
                    )
                    if 'Removable Media' in result.stdout and 'Yes' in result.stdout:
                        logging.info(f"Volume amovible trouvé: {volume}")
                        return volume
                except Exception as e:
                    logging.debug(f"Erreur lors de la vérification de {volume}: {e}")
        
        return None
    
    def get_mount_point(self, volume_path):
        """Obtenir le point de montage d'un volume"""
        try:
            result = subprocess.run(
                ['diskutil', 'info', str(volume_path)],
                capture_output=True,
                text=True,
                check=True
            )
            for line in result.stdout.split('\n'):
                if 'Device Node' in line:
                    return line.split(':')[1].strip()
        except Exception as e:
            logging.error(f"Erreur lors de l'obtention du device node: {e}")
        return None
    
    def unmount_volume(self, volume_path):
        """Démonter un volume"""
        try:
            logging.info(f"Démontage de {volume_path}...")
            subprocess.run(['diskutil', 'unmount', str(volume_path)], check=True)
            return True
        except subprocess.CalledProcessError as e:
            logging.error(f"Erreur lors du démontage: {e}")
            return False
    
    def mount_clean(self, device_node, mount_point=None):
        """Monter le volume avec les options pour bloquer les métadonnées Apple"""
        if mount_point is None:
            mount_point = f"/Volumes/{self.config['joey_volume_name']}"
        
        try:
            # Créer le point de montage si nécessaire
            os.makedirs(mount_point, exist_ok=True)
            
            logging.info(f"Montage propre de {device_node} vers {mount_point}...")
            
            # Options de montage pour éviter les métadonnées Apple
            mount_options = [
                'noappledouble',  # Pas de fichiers ._*
                'noapplexattr',   # Pas d'attributs étendus
                'nodev',          # Sécurité
                'nosuid',         # Sécurité
                'noowners'        # Ignorer les propriétaires
            ]
            
            # Monter avec les options
            cmd = ['sudo', 'mount', '-t', 'msdos', '-o', ','.join(mount_options), device_node, mount_point]
            subprocess.run(cmd, check=True)
            
            logging.info(f"Volume monté avec succès sur {mount_point}")
            return mount_point
            
        except subprocess.CalledProcessError as e:
            logging.error(f"Erreur lors du montage: {e}")
            return None
    
    def clean_metadata(self, path):
        """Nettoyer récursivement les métadonnées Apple d'un répertoire"""
        path = Path(path)
        cleaned_files = []
        
        for item in path.rglob('*'):
            # Vérifier les extensions bloquées
            if any(item.name.endswith(ext) for ext in self.config['blocked_extensions']):
                try:
                    if item.is_file():
                        item.unlink()
                        cleaned_files.append(str(item))
                        logging.info(f"Supprimé: {item}")
                    elif item.is_dir():
                        shutil.rmtree(item)
                        cleaned_files.append(str(item))
                        logging.info(f"Supprimé (répertoire): {item}")
                except Exception as e:
                    logging.error(f"Erreur lors de la suppression de {item}: {e}")
            
            # Vérifier les préfixes bloqués
            elif any(item.name.startswith(prefix) for prefix in self.config['blocked_prefixes']):
                try:
                    if item.is_file():
                        item.unlink()
                        cleaned_files.append(str(item))
                        logging.info(f"Supprimé: {item}")
                except Exception as e:
                    logging.error(f"Erreur lors de la suppression de {item}: {e}")
        
        return cleaned_files
    
    def backup_saves(self, joey_path):
        """Sauvegarder les fichiers de sauvegarde"""
        joey_path = Path(joey_path)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_path = self.backup_dir / timestamp
        backup_path.mkdir(exist_ok=True)
        
        backed_up = []
        
        # Sauvegarder les fichiers .sav, .eep, .sra, .fla
        save_extensions = ['.sav', '.eep', '.sra', '.fla', '.mpk']
        
        for item in joey_path.rglob('*'):
            if item.is_file() and item.suffix.lower() in save_extensions:
                try:
                    dest = backup_path / item.relative_to(joey_path)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(item, dest)
                    backed_up.append(str(item))
                    logging.info(f"Sauvegardé: {item}")
                except Exception as e:
                    logging.error(f"Erreur lors de la sauvegarde de {item}: {e}")
        
        return backed_up, backup_path
    
    def transfer_rom(self, source_path, joey_path, clean_before=True):
        """Transférer une ROM vers le JoeyN64"""
        source = Path(source_path)
        joey = Path(joey_path)
        
        if not source.exists():
            logging.error(f"Fichier source introuvable: {source}")
            return False
        
        if not joey.exists():
            logging.error(f"JoeyN64 non trouvé: {joey}")
            return False
        
        # Nettoyer avant le transfert si demandé
        if clean_before and self.config['auto_clean']:
            logging.info("Nettoyage des métadonnées avant transfert...")
            self.clean_metadata(joey)
        
        # Backup des saves si activé
        if self.config['auto_backup']:
            logging.info("Sauvegarde des saves...")
            self.backup_saves(joey)
        
        # Choisir la méthode de transfert
        use_staged = self.config.get('use_staged_write', True) and STAGED_WRITE_AVAILABLE
        
        if use_staged:
            # NOUVEAU: Utiliser le système staged write (résout le problème FAT de macOS)
            logging.info("🚀 Utilisation du système STAGED WRITE (mode Windows FAT)")
            
            if self.staged_manager is None:
                self.staged_manager = StagedWriteManager(joey, self.staging_dir)
            
            try:
                if self.staged_manager.staged_transfer(source, source.name):
                    logging.info("✓ Transfert staged réussi!")
                    
                    # Nettoyer après le transfert
                    if self.config['auto_clean']:
                        time.sleep(0.5)
                        logging.info("Nettoyage des métadonnées après transfert...")
                        self.clean_metadata(joey)
                    
                    return True
                else:
                    logging.error("✗ Échec du transfert staged")
                    return False
                    
            except Exception as e:
                logging.error(f"Erreur lors du transfert staged: {e}")
                logging.info("Fallback vers transfert direct...")
                use_staged = False
        
        if not use_staged:
            # Mode classique (compatibilité)
            logging.info("Utilisation du transfert DIRECT (mode classique)")
            try:
                dest = joey / source.name
                logging.info(f"Transfert de {source} vers {dest}...")
                shutil.copy2(source, dest)
                logging.info("Transfert réussi!")
                
                # Nettoyer après le transfert
                if self.config['auto_clean']:
                    time.sleep(0.5)
                    logging.info("Nettoyage des métadonnées après transfert...")
                    self.clean_metadata(joey)
                
                return True
            except Exception as e:
                logging.error(f"Erreur lors du transfert: {e}")
                return False
    
    def remount_clean(self):
        """Démonter et remonter le JoeyN64 avec des options propres"""
        # Trouver le Joey
        joey = self.find_joey_device()
        if not joey:
            logging.error("JoeyN64 non trouvé!")
            return False
        
        # Obtenir le device node
        device_node = self.get_mount_point(joey)
        if not device_node:
            logging.error("Impossible d'obtenir le device node!")
            return False
        
        # Démonter
        if not self.unmount_volume(joey):
            return False
        
        time.sleep(1)
        
        # Remonter proprement
        clean_mount = self.mount_clean(device_node)
        if clean_mount:
            logging.info(f"JoeyN64 remonté proprement sur {clean_mount}")
            return True
        
        return False


def main():
    """Point d'entrée principal"""
    import argparse
    
    parser = argparse.ArgumentParser(description='JoeyN64 Manager pour macOS')
    parser.add_argument('command', choices=['find', 'clean', 'remount', 'transfer', 'backup'],
                       help='Commande à exécuter')
    parser.add_argument('--file', help='Fichier ROM à transférer (pour transfer)')
    parser.add_argument('--no-clean', action='store_true', help='Ne pas nettoyer avant/après le transfert')
    
    args = parser.parse_args()
    
    manager = JoeyN64Manager()
    
    if args.command == 'find':
        joey = manager.find_joey_device()
        if joey:
            print(f"✓ JoeyN64 trouvé: {joey}")
        else:
            print("✗ JoeyN64 non trouvé")
            sys.exit(1)
    
    elif args.command == 'clean':
        joey = manager.find_joey_device()
        if joey:
            print(f"Nettoyage de {joey}...")
            cleaned = manager.clean_metadata(joey)
            print(f"✓ {len(cleaned)} fichier(s) nettoyé(s)")
        else:
            print("✗ JoeyN64 non trouvé")
            sys.exit(1)
    
    elif args.command == 'remount':
        print("Remontage du JoeyN64...")
        if manager.remount_clean():
            print("✓ Remontage réussi")
        else:
            print("✗ Échec du remontage")
            sys.exit(1)
    
    elif args.command == 'transfer':
        if not args.file:
            print("✗ Veuillez spécifier un fichier avec --file")
            sys.exit(1)
        
        joey = manager.find_joey_device()
        if joey:
            clean_before = not args.no_clean
            if manager.transfer_rom(args.file, joey, clean_before):
                print("✓ Transfert réussi")
            else:
                print("✗ Échec du transfert")
                sys.exit(1)
        else:
            print("✗ JoeyN64 non trouvé")
            sys.exit(1)
    
    elif args.command == 'backup':
        joey = manager.find_joey_device()
        if joey:
            print("Sauvegarde des saves...")
            files, backup_path = manager.backup_saves(joey)
            print(f"✓ {len(files)} fichier(s) sauvegardé(s) dans {backup_path}")
        else:
            print("✗ JoeyN64 non trouvé")
            sys.exit(1)


if __name__ == '__main__':
    main()
