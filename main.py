import sys
import subprocess
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QObject
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                            QHBoxLayout, QLabel, QPushButton, QTextEdit,
                            QSplitter, QScrollArea)
from PyQt6.QtGui import QFont, QColor

COLORS = {
    'blue': '#3333FF',
    'blue_light': '#6666FF',
    'blue_dark': '#0000CC',
    'gray': '#D9D9D9',
    'gray_dark': '#E0E0E0',
    'white': '#FFFFFF',
    'green': '#4CAF50',
    'red': '#F44336',
    'orange': '#FF9800',
    'yellow': '#FFEB3B'
}

class DiskInfoWorker(QObject):
    gpt_info_ready = pyqtSignal(str)
    ntfs_info_ready = pyqtSignal(str)
    detailed_info_ready = pyqtSignal(str)
    error_occurred = pyqtSignal(str)
    finished = pyqtSignal()
    
    def __init__(self):
        super().__init__()
    
    def run(self):
        try:
            gpt_info = self.get_gpt_info_improved()
            self.gpt_info_ready.emit(gpt_info)
            
            ntfs_info = self.get_ntfs_info_improved()
            self.ntfs_info_ready.emit(ntfs_info)
            
            detailed_info = self.get_detailed_info_improved()
            self.detailed_info_ready.emit(detailed_info)
            
        except Exception as e:
            self.error_occurred.emit(f"ошибка: {str(e)}")
        finally:
            self.finished.emit()
    
    def get_gpt_info_improved(self):
        info = "=" * 60 + "\n"
        info += "GPT РАЗМЕТКА ДИСКА\n"
        info += "=" * 60 + "\n\n"
        
        #информация о диске через powershell
        disk_cmd = '''
        powershell -Command "
        $disk = Get-Disk -Number 0
        
        Write-Output '=== ОБЩАЯ ИНФОРМАЦИЯ О ДИСКЕ ==='
        Write-Output 'Модель: ' + $disk.FriendlyName
        Write-Output 'Размер: ' + [math]::Round($disk.Size/1GB, 2) + ' ГБ'
        Write-Output 'Разметка: ' + $disk.PartitionStyle
        Write-Output 'Тип шины: ' + $disk.BusType
        Write-Output 'Состояние: ' + $disk.HealthStatus
        Write-Output ''
        
        Write-Output '=== РАЗДЕЛЫ НА ДИСКЕ ==='
        $partitions = Get-Partition -DiskNumber 0
        
        $partitionTable = @()
        foreach ($part in $partitions) {
            $obj = New-Object PSObject
            $obj | Add-Member -MemberType NoteProperty -Name 'Номер' -Value $part.PartitionNumber
            $obj | Add-Member -MemberType NoteProperty -Name 'Буква' -Value $part.DriveLetter
            $obj | Add-Member -MemberType NoteProperty -Name 'РазмерГБ' -Value ([math]::Round($part.Size/1GB, 2))
            $obj | Add-Member -MemberType NoteProperty -Name 'Тип' -Value $part.Type
            $obj | Add-Member -MemberType NoteProperty -Name 'СмещениеГБ' -Value ([math]::Round($part.Offset/1GB, 2))
            
            if ($part.DriveLetter) {
                $vol = Get-Volume -DriveLetter $part.DriveLetter -ErrorAction SilentlyContinue
                if ($vol) {
                    $obj | Add-Member -MemberType NoteProperty -Name 'ФайловаяСистема' -Value $vol.FileSystem
                    $obj | Add-Member -MemberType NoteProperty -Name 'Метка' -Value $vol.FileSystemLabel
                }
            }
            
            $partitionTable += $obj
        }
        
        $partitionTable | Format-Table Номер, Буква, @{Name='Размер(ГБ)';Expression={$_.РазмерГБ}}, Тип, ФайловаяСистема, Метка -AutoSize
        "
        '''
        
        result = subprocess.run(disk_cmd, shell=True, capture_output=True, text=True, encoding='cp866')
        if result.returncode == 0 and result.stdout.strip():
            info += result.stdout + "\n"
        else:
            info += "не удалось получить информацию о gpt через powershell\n\n"
            info += self.get_gpt_info_diskpart()
        
        return info
    
    def get_gpt_info_diskpart(self):
        info = ""
        
        diskpart_script = '''
        list disk
        select disk 0
        detail disk
        list partition
        '''
        
        import tempfile
        import os
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='cp866') as f:
            f.write(diskpart_script)
            script_file = f.name
        
        try:
            diskpart_cmd = f'diskpart /s "{script_file}"'
            result = subprocess.run(diskpart_cmd, shell=True, capture_output=True, text=True, encoding='cp866')
            
            os.unlink(script_file)
            
            if result.returncode == 0:
                lines = result.stdout.split('\n')
                relevant_lines = []
                
                for line in lines:
                    if 'Microsoft DiskPart' in line or 'Корпорация Майкрософт' in line:
                        continue
                    if 'На компьютере:' in line:
                        continue
                    if 'DISKPART>' in line:
                        continue
                    if line.strip() == '':
                        continue
                    
                    relevant_lines.append(line)
                
                info += '\n'.join(relevant_lines) + "\n"
        except:
            pass
        
        return info
    
    def get_ntfs_info_improved(self):
        info = "=" * 60 + "\n"
        info += "ФАЙЛОВЫЕ СИСТЕМЫ\n"
        info += "=" * 60 + "\n\n"
        
        #техническая информация о ntfs
        info += "1. ТЕХНИЧЕСКИЕ ХАРАКТЕРИСТИКИ NTFS (диск C:):\n"
        info += "-" * 40 + "\n"
        
        fsutil_cmd = 'cmd.exe /c fsutil fsinfo volumeinfo C:'
        result = subprocess.run(fsutil_cmd, shell=True, capture_output=True, text=True, encoding='cp866')
        
        if result.returncode == 0:
            lines = result.stdout.split('\n')
            formatted_lines = []
            
            for line in lines:
                line = line.strip()
                if line:
                    if ':' in line:
                        parts = line.split(':', 1)
                        key = parts[0].strip()
                        value = parts[1].strip() if len(parts) > 1 else ""
                        formatted_lines.append(f"{key}: {value}")
                    elif 'Поддерживает' in line or 'Возвращает' in line or 'Без' in line:
                        formatted_lines.append(f"  • {line}")
                    else:
                        formatted_lines.append(line)
            
            info += '\n'.join(formatted_lines) + "\n"
        else:
            info += "не удалось получить техническую информацию о ntfs\n"
        
        info += "\n"
        
        #информация о всех томах
        info += "2. ИНФОРМАЦИЯ О ТОМАХ:\n"
        info += "-" * 40 + "\n"
        
        volumes_cmd = '''
        powershell -Command "
        $volumes = Get-Volume | Where-Object {$_.FileSystem -ne $null} | Sort-Object DriveLetter
        
        if ($volumes) {
            Write-Output 'Всего томов: ' + ($volumes | Measure-Object).Count
            Write-Output ''
            
            foreach ($vol in $volumes) {
                $letter = if ($vol.DriveLetter) { $vol.DriveLetter + ':' } else { '(нет буквы)' }
                Write-Output 'Том ' + $letter
                Write-Output '  Файловая система: ' + $vol.FileSystem
                
                if ($vol.Size -gt 0) {
                    Write-Output '  Размер: ' + [math]::Round($vol.Size/1GB, 2) + ' ГБ'
                    Write-Output '  Свободно: ' + [math]::Round($vol.SizeRemaining/1GB, 2) + ' ГБ'
                    
                    $used = $vol.Size - $vol.SizeRemaining
                    $percent = [math]::Round(($used/$vol.Size)*100, 1)
                    Write-Output '  Использовано: ' + $percent + '%'
                }
                
                Write-Output '  Метка: ' + $vol.FileSystemLabel
                Write-Output '  Состояние: ' + $vol.HealthStatus
                Write-Output ''
            }
        } else {
            Write-Output 'не удалось получить информацию о томах'
        }
        "
        '''
        
        result = subprocess.run(volumes_cmd, shell=True, capture_output=True, text=True, encoding='cp866')
        if result.returncode == 0 and result.stdout.strip():
            info += result.stdout + "\n"
        else:
            info += "не удалось получить информацию о томах\n\n"
        
        #статистика использования дисков
        info += "3. СТАТИСТИКА ИСПОЛЬЗОВАНИЯ ДИСКОВ:\n"
        info += "-" * 40 + "\n"
        
        drives_cmd = '''
        powershell -Command "
        $drives = Get-PSDrive -PSProvider FileSystem | Where-Object {$_.Used -ne $null} | Sort-Object Name
        
        if ($drives) {
            Write-Output 'Сводная таблица:'
            Write-Output ''
            Write-Output 'Диск   Использовано(ГБ)  Свободно(ГБ)   Всего(ГБ)   Использовано(%)'
            Write-Output '-----  ----------------  ------------   ---------   --------------'
            
            foreach ($drive in $drives) {
                $usedGB = [math]::Round($drive.Used/1GB, 2)
                $freeGB = [math]::Round($drive.Free/1GB, 2)
                $totalGB = [math]::Round(($drive.Used + $drive.Free)/1GB, 2)
                
                if ($drive.Used + $drive.Free -gt 0) {
                    $percent = [math]::Round(($drive.Used/($drive.Used + $drive.Free))*100, 1)
                } else {
                    $percent = 0
                }
                
                Write-Output ('{0,-5}  {1,16}  {2,12}  {3,10}  {4,14}' -f 
                            $drive.Name, $usedGB, $freeGB, $totalGB, ($percent.ToString() + '%'))
            }
        } else {
            Write-Output 'не удалось получить статистику дисков'
        }
        "
        '''
        
        result = subprocess.run(drives_cmd, shell=True, capture_output=True, text=True, encoding='cp866')
        if result.returncode == 0 and result.stdout.strip():
            info += result.stdout + "\n"
        else:
            info += "не удалось получить статистику дисков\n"
        
        return info
    
    def get_detailed_info_improved(self):
        info = "=" * 60 + "\n"
        info += "СИСТЕМНАЯ ИНФОРМАЦИЯ\n"
        info += "=" * 60 + "\n\n"
        
        #сводная таблица разделов
        info += "1. СВОДНАЯ ТАБЛИЦА РАЗДЕЛОВ:\n"
        info += "-" * 40 + "\n"
        
        summary_cmd = '''
        powershell -Command "
        $result = @()
        
        $disks = Get-Disk | Where-Object {$_.PartitionStyle -ne $null}
        foreach ($disk in $disks) {
            $partitions = Get-Partition -DiskNumber $disk.Number -ErrorAction SilentlyContinue
            
            foreach ($part in $partitions) {
                $obj = New-Object PSObject
                $obj | Add-Member -MemberType NoteProperty -Name 'Диск' -Value $disk.Number
                $obj | Add-Member -MemberType NoteProperty -Name 'Раздел' -Value $part.PartitionNumber
                $obj | Add-Member -MemberType NoteProperty -Name 'Буква' -Value (if ($part.DriveLetter) { $part.DriveLetter + ':' } else { '-' })
                $obj | Add-Member -MemberType NoteProperty -Name 'Размер(ГБ)' -Value ([math]::Round($part.Size/1GB, 2))
                $obj | Add-Member -MemberType NoteProperty -Name 'ТипРаздела' -Value $part.Type
                
                $fs = '-'
                $label = '-'
                if ($part.DriveLetter) {
                    $vol = Get-Volume -DriveLetter $part.DriveLetter -ErrorAction SilentlyContinue
                    if ($vol) {
                        $fs = $vol.FileSystem
                        $label = if ($vol.FileSystemLabel) { $vol.FileSystemLabel } else { '-' }
                    }
                }
                
                $obj | Add-Member -MemberType NoteProperty -Name 'ФайлСистема' -Value $fs
                $obj | Add-Member -MemberType NoteProperty -Name 'Метка' -Value $label
                
                $result += $obj
            }
        }
        
        $result | Format-Table Диск, Раздел, Буква, @{Name='Размер(ГБ)';Expression={$_.'Размер(ГБ)'}}, ТипРаздела, ФайлСистема, Метка -AutoSize
        "
        '''
        
        result = subprocess.run(summary_cmd, shell=True, capture_output=True, text=True, encoding='cp866')
        if result.returncode == 0 and result.stdout.strip():
            info += result.stdout + "\n"
        else:
            info += "не удалось создать сводную таблицу\n\n"
        
        #информация о загрузочных разделах
        info += "2. ЗАГРУЗОЧНЫЕ РАЗДЕЛЫ:\n"
        info += "-" * 40 + "\n"
        
        boot_cmd = '''
        powershell -Command "
        $bootPartition = Get-Partition | Where-Object {$_.IsBoot -eq $true} | Select-Object -First 1
        
        if ($bootPartition) {
            Write-Output 'Загрузочный раздел:'
            Write-Output '  Диск: ' + $bootPartition.DiskNumber
            Write-Output '  Раздел: ' + $bootPartition.PartitionNumber
            Write-Output '  Буква: ' + $bootPartition.DriveLetter
            Write-Output '  Размер: ' + [math]::Round($bootPartition.Size/1GB, 2) + ' ГБ'
            Write-Output '  Тип: ' + $bootPartition.Type
        } else {
            Write-Output 'загрузочный раздел не найден'
        }
        
        Write-Output ''
        
        $systemPartition = Get-Partition | Where-Object {$_.IsSystem -eq $true} | Select-Object -First 1
        
        if ($systemPartition) {
            Write-Output 'Системный раздел:'
            Write-Output '  Диск: ' + $systemPartition.DiskNumber
            Write-Output '  Раздел: ' + $systemPartition.PartitionNumber
            Write-Output '  Буква: ' + $systemPartition.DriveLetter
            Write-Output '  Размер: ' + [math]::Round($systemPartition.Size/1GB, 2) + ' ГБ'
            Write-Output '  Тип: ' + $systemPartition.Type
        } else {
            Write-Output 'системный раздел не найден'
        }
        "
        '''
        
        result = subprocess.run(boot_cmd, shell=True, capture_output=True, text=True, encoding='cp866')
        if result.returncode == 0 and result.stdout.strip():
            info += result.stdout + "\n"
        else:
            info += "не удалось получить информацию о загрузочных разделах\n\n"
        
        #общая статистика
        info += "3. ОБЩАЯ СТАТИСТИКА:\n"
        info += "-" * 40 + "\n"
        
        stats_cmd = '''
        powershell -Command "
        $disks = Get-Disk
        $partitions = Get-Partition
        
        Write-Output 'Всего дисков: ' + ($disks | Measure-Object).Count
        Write-Output 'Всего разделов: ' + ($partitions | Measure-Object).Count
        
        $volumes = Get-Volume | Where-Object {$_.FileSystem -ne $null}
        $fsStats = @{}
        
        foreach ($vol in $volumes) {
            $fs = $vol.FileSystem
            if (-not $fsStats.ContainsKey($fs)) {
                $fsStats[$fs] = 0
            }
            $fsStats[$fs]++
        }
        
        Write-Output ''
        Write-Output 'Файловые системы:'
        foreach ($fs in $fsStats.Keys | Sort-Object) {
            Write-Output '  ' + $fs + ': ' + $fsStats[$fs] + ' том(ов)'
        }
        "
        '''
        
        result = subprocess.run(stats_cmd, shell=True, capture_output=True, text=True, encoding='cp866')
        if result.returncode == 0 and result.stdout.strip():
            info += result.stdout + "\n"
        else:
            info += "не удалось получить общую статистику\n"
        
        return info


class StyledButton(QPushButton):
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setStyleSheet(f"""
            QPushButton {{
                font-family: 'Century Gothic';
                font-size: 12px;
                font-weight: bold;
                color: {COLORS['white']};
                background-color: {COLORS['blue']};
                border: none;
                border-radius: 6px;
                padding: 10px 15px;
                min-height: 30px;
            }}
            QPushButton:hover {{
                background-color: {COLORS['blue_light']};
            }}
            QPushButton:pressed {{
                background-color: {COLORS['blue_dark']};
            }}
            QPushButton:disabled {{
                background-color: {COLORS['gray_dark']};
                color: {COLORS['white']};
            }}
        """)


class ScrollableTextEdit(QScrollArea):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        
        container = QWidget()
        self.setWidget(container)
        
        self.layout = QVBoxLayout(container)
        
        self.text_edit = QTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setStyleSheet(f"""
            QTextEdit {{
                font-family: 'Consolas';
                font-size: 11px;
                background-color: #F8F9FA;
                border: 2px solid {COLORS['blue']};
                border-radius: 8px;
                padding: 12px;
            }}
        """)
        
        self.layout.addWidget(self.text_edit)
    
    def setText(self, text):
        self.text_edit.setText(text)
    
    def clear(self):
        self.text_edit.clear()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.worker_thread = None
        self.worker = None
        self.setupUI()
        
    def setupUI(self):
        font = QFont("Century Gothic")
        QApplication.setFont(font)
        
        self.setWindowTitle("GPT и NTFS - информация о системе")
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(0, 0, 0, 0)
        
        top_panel = QWidget()
        top_panel.setStyleSheet(f"background-color: {COLORS['gray']};")
        top_layout = QVBoxLayout(top_panel)
        top_layout.setContentsMargins(20, 15, 20, 15)
        
        title = QLabel("GPT РАЗМЕТКА И ФАЙЛОВЫЕ СИСТЕМЫ")
        title.setStyleSheet(f"""
            QLabel {{
                font-family: 'Century Gothic';
                font-size: 18px;
                font-weight: bold;
                color: {COLORS['blue']};
                padding: 10px;
                background-color: {COLORS['white']};
                border-radius: 8px;
                qproperty-alignment: AlignCenter;
                border: 2px solid {COLORS['blue']};
            }}
        """)
        top_layout.addWidget(title)
        
        button_panel = QWidget()
        button_layout = QHBoxLayout(button_panel)
        button_layout.setSpacing(15)
        
        self.refresh_btn = StyledButton("ОБНОВИТЬ ИНФОРМАЦИЮ")
        self.refresh_btn.clicked.connect(self.refreshInfo)
        
        self.clear_btn = StyledButton("ОЧИСТИТЬ")
        self.clear_btn.clicked.connect(self.clearInfo)
        
        button_layout.addWidget(self.refresh_btn)
        button_layout.addWidget(self.clear_btn)
        button_layout.addStretch()
        
        top_layout.addWidget(button_panel)
        main_layout.addWidget(top_panel)
        
        #горизонтальный сплиттер вместо вертикального
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setStyleSheet(f"""
            QSplitter::handle {{
                background-color: {COLORS['blue']};
                width: 4px;
            }}
        """)
        
        #левая панель для gpt информации
        gpt_panel = QWidget()
        gpt_layout = QVBoxLayout(gpt_panel)
        gpt_layout.setContentsMargins(10, 10, 10, 10)
        gpt_layout.setSpacing(5)
        
        gpt_title = QLabel("GPT РАЗМЕТКА ДИСКА")
        gpt_title.setStyleSheet(f"""
            QLabel {{
                font-family: 'Century Gothic';
                font-size: 14px;
                font-weight: bold;
                color: {COLORS['blue']};
                padding: 8px;
                border-bottom: 3px solid {COLORS['blue']};
                qproperty-alignment: AlignCenter;
                background-color: {COLORS['white']};
                border-radius: 6px;
            }}
        """)
        gpt_layout.addWidget(gpt_title)
        
        self.gpt_text = ScrollableTextEdit()
        gpt_layout.addWidget(self.gpt_text)
        
        #правая панель для ntfs информации
        ntfs_panel = QWidget()
        ntfs_layout = QVBoxLayout(ntfs_panel)
        ntfs_layout.setContentsMargins(10, 10, 10, 10)
        ntfs_layout.setSpacing(5)
        
        ntfs_title = QLabel("ФАЙЛОВЫЕ СИСТЕМЫ")
        ntfs_title.setStyleSheet(f"""
            QLabel {{
                font-family: 'Century Gothic';
                font-size: 14px;
                font-weight: bold;
                color: {COLORS['blue']};
                padding: 8px;
                border-bottom: 3px solid {COLORS['blue']};
                qproperty-alignment: AlignCenter;
                background-color: {COLORS['white']};
                border-radius: 6px;
            }}
        """)
        ntfs_layout.addWidget(ntfs_title)
        
        self.ntfs_text = ScrollableTextEdit()
        ntfs_layout.addWidget(self.ntfs_text)
        
        splitter.addWidget(gpt_panel)
        splitter.addWidget(ntfs_panel)
        splitter.setSizes([500, 500])
        
        main_layout.addWidget(splitter, 1)
        
        self.statusBar().setStyleSheet(f"""
            QStatusBar {{
                background-color: {COLORS['gray']};
                color: {COLORS['blue']};
                font-family: 'Century Gothic';
                font-size: 10px;
            }}
        """)
        self.statusBar().showMessage("готово к получению информации. нажмите 'обновить информацию'")
        
    def showEvent(self, event):
        super().showEvent(event)
        self.showFullScreen()
        
    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        elif event.key() == Qt.Key.Key_R and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.refreshInfo()
        elif event.key() == Qt.Key.Key_C and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.clearInfo()
            
    def refreshInfo(self):
        self.refresh_btn.setEnabled(False)
        self.clear_btn.setEnabled(False)
        self.statusBar().showMessage("получение информации о системе...")
        
        self.gpt_text.setText("получение информации о gpt разметке...")
        self.ntfs_text.setText("получение информации о файловых системах...")
        
        self.stopWorker()
        
        self.worker_thread = QThread()
        self.worker = DiskInfoWorker()
        self.worker.moveToThread(self.worker_thread)
        
        self.worker_thread.started.connect(self.worker.run)
        self.worker.gpt_info_ready.connect(self.updateGptInfo)
        self.worker.ntfs_info_ready.connect(self.updateNtfsInfo)
        self.worker.detailed_info_ready.connect(self.updateDetailedInfo)
        self.worker.error_occurred.connect(self.showError)
        self.worker.finished.connect(self.worker_thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.worker_thread.finished.connect(self.worker_thread.deleteLater)
        self.worker_thread.finished.connect(self.onWorkerFinished)
        
        self.worker_thread.start()
    
    def stopWorker(self):
        try:
            if hasattr(self, 'worker_thread') and self.worker_thread:
                if self.worker_thread.isRunning():
                    self.worker_thread.quit()
                    self.worker_thread.wait(1000)
        except:
            pass
        finally:
            self.worker_thread = None
            self.worker = None
    
    def onWorkerFinished(self):
        self.refresh_btn.setEnabled(True)
        self.clear_btn.setEnabled(True)
        self.statusBar().showMessage("информация получена")
        
    def updateGptInfo(self, info):
        self.gpt_text.setText(info)
        
    def updateNtfsInfo(self, info):
        self.ntfs_text.setText(info)
        
    def updateDetailedInfo(self, info):
        current_text = self.ntfs_text.text_edit.toPlainText()
        if current_text:
            self.ntfs_text.setText(current_text + "\n\n" + info)
        else:
            self.ntfs_text.setText(info)
        
    def showError(self, error_msg):
        self.statusBar().showMessage(f"ошибка: {error_msg[:50]}...")
        self.ntfs_text.setText(f"ошибка: {error_msg}\n\nпопробуйте перезапустить программу.")
        
    def clearInfo(self):
        self.gpt_text.clear()
        self.ntfs_text.clear()
        self.statusBar().showMessage("данные очищены")
        
    def closeEvent(self, event):
        try:
            self.stopWorker()
        except:
            pass
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    
    app.setStyle('Fusion')
    
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec())