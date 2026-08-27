import customtkinter as ctk
import tkinter as tk
import cv2
import numpy as np
import mss
import pyaudio
import wave
import threading
import time
from datetime import datetime

# --- UI Configuration ---
ctk.set_appearance_mode("Dark")

class ScreenRecordOP(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()

        # --- Window Setup ---
        self.title("Screen Record OP")
        self.geometry("680x480")
        self.resizable(False, False)
        
        # --- Built-in App Icon ---
        self.icon_b64 = "R0lGODlhEAAQAPMAAP/w8P///97e3v/MzP/m5v/q6v/7+/f39//39/b29v/z8/f39/b29v/z8/f39/b29iH5BAAAAAAALAAAAAAQABAAAAQ8EMlJq7046827/2AojmRpnmiqrmzrvnAsz3Rt33iu73zv/8CgcEgsGo/IpHLJbDqf0Kh0Sq1ar9isdqtEAAA7"
        try:
            icon_image = tk.PhotoImage(data=self.icon_b64)
            self.iconphoto(False, icon_image)
        except Exception:
            pass 

        # --- Threading Events ---
        self.is_recording = threading.Event()
        self.is_paused = threading.Event()
        
        # --- System Variables ---
        self.fps: float = 30.0
        self.output_video: str = ""
        self.output_audio: str = ""
        
        # --- Audio Settings ---
        self.chunk: int = 1024
        self.sample_format = pyaudio.paInt16
        self.channels: int = 2
        self.fs: int = 44100
        self.audio_frames: list = []

        # --- Fonts ---
        self.font_title = ctk.CTkFont(family="Segoe UI", size=30, weight="bold")
        self.font_main = ctk.CTkFont(family="Segoe UI", size=15, weight="bold")
        
        self.setup_ui()

    def setup_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        
        # Header
        self.title_label = ctk.CTkLabel(self, text="SCREEN RECORDING OP", font=self.font_title, text_color="#D90429")
        self.title_label.grid(row=0, column=0, pady=(25, 5))
        
        self.dev_label = ctk.CTkLabel(self, text="Development Edition", font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"))
        self.dev_label.grid(row=1, column=0, pady=(0, 25))

        # Settings Panel
        self.settings_frame = ctk.CTkFrame(self, width=550, corner_radius=12, fg_color="#1A1A1D")
        self.settings_frame.grid(row=2, column=0, padx=20, pady=10, sticky="ew")
        
        self.quality_label = ctk.CTkLabel(self.settings_frame, text="Render Quality:", font=self.font_main, text_color="#E0E0E0")
        self.quality_label.grid(row=0, column=0, padx=30, pady=20)
        
        self.quality_combo = ctk.CTkComboBox(
            self.settings_frame, 
            values=["Low (Recommended)", "Mid", "High"], 
            font=self.font_main, 
            width=220, 
            fg_color="#2D2D30", 
            border_color="#D90429", 
            button_color="#D90429", 
            button_hover_color="#8B0000"
        )
        self.quality_combo.set("Low (Recommended)")
        self.quality_combo.grid(row=0, column=1, padx=20, pady=20)

        # Status Display
        self.status_label = ctk.CTkLabel(self, text="System: Standby | Ready to Record", font=self.font_main, text_color="#7F8C8D")
        self.status_label.grid(row=3, column=0, pady=(25, 15))

        # Controls Panel
        self.controls_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.controls_frame.grid(row=4, column=0, pady=10)

        self.btn_start = ctk.CTkButton(self.controls_frame, text="▶ START", font=self.font_main, fg_color="#8B0000", hover_color="#5C0000", command=self.start_recording)
        self.btn_start.grid(row=0, column=0, padx=15)

        self.btn_pause = ctk.CTkButton(self.controls_frame, text="⏸ PAUSE", font=self.font_main, fg_color="#4A4E69", hover_color="#22223B", state="disabled", command=self.toggle_pause)
        self.btn_pause.grid(row=0, column=1, padx=15)

        self.btn_stop = ctk.CTkButton(self.controls_frame, text="⏹ STOP", font=self.font_main, fg_color="#2B2D42", hover_color="#1A1A1D", state="disabled", command=self.stop_recording)
        self.btn_stop.grid(row=0, column=2, padx=15)

    def start_recording(self) -> None:
        self.is_recording.set()
        self.is_paused.clear()
        
        self.btn_start.configure(state="disabled")
        self.btn_pause.configure(state="normal", text="⏸ PAUSE")
        self.btn_stop.configure(state="normal")
        self.status_label.configure(text="System: RECORDING ACTIVE...", text_color="#D90429")
        
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        self.output_video = f"Video_OP_{timestamp}.mp4"
        self.output_audio = f"Audio_OP_{timestamp}.wav"
        
        threading.Thread(target=self.process_video_stream, daemon=True).start()
        threading.Thread(target=self.process_audio_stream, daemon=True).start()

    def toggle_pause(self) -> None:
        if self.is_paused.is_set():
            self.is_paused.clear()
            self.btn_pause.configure(text="⏸ PAUSE")
            self.status_label.configure(text="System: RECORDING ACTIVE...", text_color="#D90429")
        else:
            self.is_paused.set()
            self.btn_pause.configure(text="▶ RESUME")
            self.status_label.configure(text="System: PAUSED", text_color="#FCA311")

    def stop_recording(self) -> None:
        self.is_recording.clear()
        self.is_paused.clear()
        
        self.btn_start.configure(state="normal")
        self.btn_pause.configure(state="disabled", text="⏸ PAUSE")
        self.btn_stop.configure(state="disabled")
        self.status_label.configure(text="System: SUCCESS. File saved locally.", text_color="#00BFFF")

    def process_video_stream(self) -> None:
        try:
            with mss.mss() as sct:
                monitor = sct.monitors[1]
                width, height = monitor["width"], monitor["height"]
                
                selected_q = self.quality_combo.get()
                scale = 1.0 if "High" in selected_q else 0.75 if "Mid" in selected_q else 0.5
                out_width, out_height = int(width * scale), int(height * scale)

                # Fallback format string compatible with legacy Windows OpenCV builds
                fourcc = cv2.VideoWriter_fourcc(*"XVID")
                out = cv2.VideoWriter(self.output_video.replace(".mp4", ".avi"), fourcc, self.fps, (out_width, out_height))
                frame_duration = 1.0 / self.fps

                while self.is_recording.is_set():
                    start_time = time.perf_counter()
                    
                    if not self.is_paused.is_set():
                        img = np.array(sct.grab(monitor))
                        frame = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
                        
                        if scale != 1.0:
                            frame = cv2.resize(frame, (out_width, out_height), interpolation=cv2.INTER_LINEAR)
                            
                        out.write(frame)
                        
                    elapsed = time.perf_counter() - start_time
                    sleep_time = frame_duration - elapsed
                    if sleep_time > 0:
                        time.sleep(sleep_time)
                        
                out.release()
        except Exception as e:
            self.status_label.configure(text=f"Video Error: {str(e)}", text_color="#FF0000")

    def process_audio_stream(self) -> None:
        p = pyaudio.PyAudio()
        stream = None
        try:
            stream = p.open(format=self.sample_format, channels=self.channels,
                            rate=self.fs, frames_per_buffer=self.chunk, input=True)
            self.audio_frames.clear()

            while self.is_recording.is_set():
                if not self.is_paused.is_set():
                    data = stream.read(self.chunk, exception_on_overflow=False)
                    self.audio_frames.append(data)
                else:
                    time.sleep(0.1)
        except Exception:
            pass 
        finally:
            if stream:
                try:
                    stream.stop_stream()
                    stream.close()
                except Exception:
                    pass
            p.terminate()

            if self.audio_frames:
                try:
                    with wave.open(self.output_audio, 'wb') as wf:
                        wf.setnchannels(self.channels)
                        wf.setsampwidth(p.get_sample_size(self.sample_format))
                        wf.setframerate(self.fs)
                        wf.writeframes(b''.join(self.audio_frames))
                except Exception:
                    pass

if __name__ == "__main__":
    app = ScreenRecordOP()
    app.mainloop()
