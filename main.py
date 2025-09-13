import math
import tkinter as tk
from tkinter import ttk
from kinematics import forward_kinematics, to_radians


class ExcavatorApp:
	def __init__(self, root: tk.Tk) -> None:
		self.root = root
		self.root.title("Excavator Simulator")

		self.width = 900
		self.height = 600
		self.canvas = tk.Canvas(root, width=self.width, height=self.height, bg="#f2f5f7")
		self.canvas.pack(fill=tk.BOTH, expand=True)

		# UI frame (top-right)
		self.ui_frame = ttk.Frame(root)
		self.ui_frame.place(relx=1.0, rely=0.0, anchor="ne")

		# Bottom log panel
		from tkinter.scrolledtext import ScrolledText
		self.log_frame = ttk.Frame(root)
		self.log_frame.pack(side=tk.BOTTOM, fill=tk.X)
		self.log_text = ScrolledText(self.log_frame, height=6, state=tk.DISABLED)
		self.log_text.pack(side=tk.LEFT, fill=tk.X, expand=True)

		self.boom_len_var = tk.DoubleVar(value=200.0)
		self.stick_len_var = tk.DoubleVar(value=160.0)
		self.bucket_len_var = tk.DoubleVar(value=90.0)

		self._build_controls(self.ui_frame)

		# World origin (turret pivot) centered horizontally, above ground
		self.origin_x = self.width * 0.35
		self.origin_y = self.height * 0.65
		self.ground_y = self.origin_y + 60

		# Angles (absolute for simplicity, radians)
		self.boom_angle = to_radians(25)
		self.stick_angle = to_radians(5)
		self.bucket_angle = to_radians(-30)

		# Fixed ground anchor under initial bucket tip
		_init_boom = float(self.boom_len_var.get())
		_init_stick = float(self.stick_len_var.get())
		_init_bucket = float(self.bucket_len_var.get())
		_, _, (_tip_x, _tip_y) = forward_kinematics(_init_boom, _init_stick, _init_bucket, self.boom_angle, self.stick_angle, self.bucket_angle)
		self.bucket_anchor_x = self.origin_x + _tip_x

		# Animation state
		self.phase = "bucket"
		self.phase_dir = 1
		self.phase_counter = 0

		# Measurement storage and solving flags
		self.bucket_measurements = []  # (bucket_angle, distance)
		self.stick_measurements = []   # (stick_angle, bucket_angle, distance)
		self.boom_measurements = []    # (boom_angle, stick_angle, bucket_angle, distance)
		self.bucket_len_solved = False
		self.stick_len_solved = False
		self.boom_len_solved = False
		self.samples_bucket_target = 30
		self.samples_stick_target = 30
		self.samples_boom_target = 30

		# Draw static base
		self._draw_base()
		self._schedule_animation()

	def _build_controls(self, frame: ttk.Frame) -> None:
		for child in frame.winfo_children():
			child.destroy()

		padx = 8
		pady = 4

		label = ttk.Label(frame, text="Длины (пиксели)", font=("Segoe UI", 10, "bold"))
		label.grid(row=0, column=0, columnspan=2, sticky="e", padx=padx, pady=(10, 6))

		# Boom
		ttk.Label(frame, text="Стрела:").grid(row=1, column=0, sticky="e", padx=padx, pady=pady)
		boom_entry = ttk.Entry(frame, textvariable=self.boom_len_var, width=8)
		boom_entry.grid(row=1, column=1, sticky="e", padx=padx, pady=pady)

		# Stick
		ttk.Label(frame, text="Рукоять:").grid(row=2, column=0, sticky="e", padx=padx, pady=pady)
		stick_entry = ttk.Entry(frame, textvariable=self.stick_len_var, width=8)
		stick_entry.grid(row=2, column=1, sticky="e", padx=padx, pady=pady)

		# Bucket
		ttk.Label(frame, text="Ковш:").grid(row=3, column=0, sticky="e", padx=padx, pady=pady)
		bucket_entry = ttk.Entry(frame, textvariable=self.bucket_len_var, width=8)
		bucket_entry.grid(row=3, column=1, sticky="e", padx=padx, pady=pady)

		btn = ttk.Button(frame, text="Применить", command=self._on_apply)
		btn.grid(row=4, column=0, columnspan=2, sticky="ew", padx=padx, pady=(6, 10))

	def _on_apply(self) -> None:
		# Redraw immediately using new lengths
		self._draw()

	def _schedule_animation(self) -> None:
		self._draw()
		self.root.after(25, self._animate)

	def _animate(self) -> None:
		# Controlled phases: bucket -> stick -> boom
		if self.phase == "bucket":
			step_deg = 2.0
			self.bucket_angle += self.phase_dir * to_radians(step_deg)
			if self.bucket_angle < to_radians(-60) or self.bucket_angle > to_radians(30):
				self.phase_dir *= -1
				self._log_direction_change("Ковш", step_deg, self.phase_dir)
			# Transition when enough samples collected
			if len(self.bucket_measurements) >= self.samples_bucket_target and not self.bucket_len_solved:
				self._solve_bucket_length()
				self.phase = "stick"
				self.phase_dir = 1
		elif self.phase == "stick":
			step_deg = 2.0
			self.stick_angle += self.phase_dir * to_radians(step_deg)
			if self.stick_angle < to_radians(-20) or self.stick_angle > to_radians(35):
				self.phase_dir *= -1
				self._log_direction_change("Рукоять", step_deg, self.phase_dir)
			if len(self.stick_measurements) >= self.samples_stick_target and not self.stick_len_solved:
				self._solve_stick_length()
				self.phase = "boom"
				self.phase_dir = 1
		elif self.phase == "boom":
			step_deg = 1.8
			self.boom_angle += self.phase_dir * to_radians(step_deg)
			if self.boom_angle < to_radians(5) or self.boom_angle > to_radians(45):
				self.phase_dir *= -1
				self._log_direction_change("Стрела", step_deg, self.phase_dir)
			if len(self.boom_measurements) >= self.samples_boom_target and not self.boom_len_solved:
				self._solve_boom_length()
				# All solved; announce once
				self._append_log("Все длины найдены. Продолжается анимация с вычисленными параметрами.")
				self.phase = "bucket"
				self.boom_len_solved = False
				self.bucket_len_solved = False
				self.stick_len_solved = False
				self.bucket_measurements = []
				self.stick_measurements = []
				self.boom_measurements = []

		self._schedule_animation()

	def _draw_base(self) -> None:
		# Ground
		g_y = self.ground_y
		self.canvas.create_rectangle(0, g_y, self.width, self.height, fill="#d6e3eb", outline="")
		# Body / turret placeholder
		x0, y0 = self._world_to_canvas(self.origin_x - 70, self.origin_y - 40)
		x1, y1 = self._world_to_canvas(self.origin_x + 40, self.origin_y + 30)
		self.canvas.create_rectangle(x0, y0, x1, y1, fill="#ffc857", outline="#b08d2a", width=2)
		# Tracks
		tx0, ty0 = self._world_to_canvas(self.origin_x - 110, self.origin_y + 35)
		tx1, ty1 = self._world_to_canvas(self.origin_x + 80, self.origin_y + 65)
		self.canvas.create_oval(tx0, ty0, tx1, ty1, outline="#333", width=8)

	def _draw(self) -> None:
		self.canvas.delete("arm")

		boom_len = max(10.0, float(self.boom_len_var.get()))
		stick_len = max(10.0, float(self.stick_len_var.get()))
		bucket_len = max(10.0, float(self.bucket_len_var.get()))

		(boom_end_x, boom_end_y), (stick_end_x, stick_end_y), (bucket_tip_x, bucket_tip_y) = \
			forward_kinematics(boom_len, stick_len, bucket_len, self.boom_angle, self.stick_angle, self.bucket_angle)

		# Draw boom
		x0, y0 = self._world_to_canvas(self.origin_x, self.origin_y)
		x1, y1 = self._world_to_canvas(self.origin_x + boom_end_x, self.origin_y - boom_end_y)
		self.canvas.create_line(x0, y0, x1, y1, fill="#2d6cdf", width=10, tags=("arm",))

		# Draw stick
		x2, y2 = self._world_to_canvas(self.origin_x + boom_end_x, self.origin_y - boom_end_y)
		x3, y3 = self._world_to_canvas(self.origin_x + stick_end_x, self.origin_y - stick_end_y)
		self.canvas.create_line(x2, y2, x3, y3, fill="#5aa9e6", width=8, tags=("arm",))

		# Draw bucket
		x4, y4 = self._world_to_canvas(self.origin_x + stick_end_x, self.origin_y - stick_end_y)
		x5, y5 = self._world_to_canvas(self.origin_x + bucket_tip_x, self.origin_y - bucket_tip_y)
		self.canvas.create_line(x4, y4, x5, y5, fill="#1c77c3", width=6, tags=("arm",))

		# Line from bucket tip to fixed ground point
		ax, ay = self._world_to_canvas(self.bucket_anchor_x, self.ground_y)
		self.canvas.create_line(x5, y5, ax, ay, fill="#7a7a7a", width=2, dash=(4, 3), tags=("arm",))

		# Joints
		for (jx, jy) in [
			(self.origin_x, self.origin_y),
			(self.origin_x + boom_end_x, self.origin_y - boom_end_y),
			(self.origin_x + stick_end_x, self.origin_y - stick_end_y),
		]:
			cx, cy = self._world_to_canvas(jx, jy)
			self.canvas.create_oval(cx-5, cy-5, cx+5, cy+5, fill="#333", outline="", tags=("arm",))

		# Log distance from bucket tip to anchor each frame (in pixels)
		distance_px = math.hypot(x5 - ax, y5 - ay)
#		self._append_log(f"Расстояние до крепления: {distance_px:.1f} px")

		# Record measurements per phase
		if self.phase == "bucket":
			self.bucket_measurements.append((self.bucket_angle, distance_px))
		elif self.phase == "stick":
			self.stick_measurements.append((self.stick_angle, self.bucket_angle, distance_px))
		elif self.phase == "boom":
			self.boom_measurements.append((self.boom_angle, self.stick_angle, self.bucket_angle, distance_px))

	def _world_to_canvas(self, x: float, y: float):
		# In our canvas, origin is top-left; here we already pre-inverted y where needed
		return x, y

	def _append_log(self, text: str) -> None:
		self.log_text.config(state=tk.NORMAL)
		self.log_text.insert(tk.END, text + "\n")
		self.log_text.see(tk.END)
		self.log_text.config(state=tk.DISABLED)

	def _log_direction_change(self, joint_name: str, step_deg: float, direction: int) -> None:
		# 25 ms per frame; step_deg per frame -> deg/s
		deg_per_sec = step_deg * (1000.0 / 25.0)
		dir_text = "вверх" if direction > 0 else "вниз"
		self._append_log(f"{joint_name}: смена направления, скорость {deg_per_sec:.1f}°/с, {dir_text}")

	def _distance_model(self, boom_len: float, stick_len: float, bucket_len: float, boom_ang: float, stick_ang: float, bucket_ang: float) -> float:
		_, _, (tip_x, tip_y) = forward_kinematics(boom_len, stick_len, bucket_len, boom_ang, stick_ang, bucket_ang)
		ax, ay = self.bucket_anchor_x, self.ground_y
		px, py = self.origin_x + tip_x, self.origin_y - tip_y
		return math.hypot(px - ax, py - ay)

	def _golden_section_minimize(self, f, left: float, right: float, tol: float = 1e-3, max_iter: int = 80) -> float:
		phi = (1 + 5 ** 0.5) / 2
		resphi = 2 - phi
		x1 = left + resphi * (right - left)
		x2 = right - resphi * (right - left)
		f1 = f(x1)
		f2 = f(x2)
		for _ in range(max_iter):
			if abs(right - left) < tol:
				break
			if f1 > f2:
				left = x1
				x1 = x2
				f1 = f2
				x2 = right - resphi * (right - left)
				f2 = f(x2)
			else:
				right = x2
				x2 = x1
				f2 = f1
				x1 = left + resphi * (right - left)
				f1 = f(x1)
		return (left + right) / 2

	def _solve_bucket_length(self) -> None:
		if not self.bucket_measurements:
			return
		# Fit bucket length with boom and stick fixed
		boom_len = max(10.0, float(self.boom_len_var.get()))
		stick_len = max(10.0, float(self.stick_len_var.get()))
		def objective(L: float) -> float:
			err = 0.0
			for (bucket_ang, dist) in self.bucket_measurements:
				pred = self._distance_model(boom_len, stick_len, L, self.boom_angle, self.stick_angle, bucket_ang)
				d = pred - dist
				err += d * d
			return err
		L_est = self._golden_section_minimize(objective, 10.0, 400.0, tol=1e-2)
		self.bucket_len_var.set(L_est)
		self.bucket_len_solved = True
		self._append_log(f"Оценена длина ковша: {L_est:.2f} px по {len(self.bucket_measurements)} измерениям")

	def _solve_stick_length(self) -> None:
		if not self.stick_measurements or not self.bucket_len_solved:
			return
		# Fit stick length with boom fixed, using measured stick and bucket angles
		boom_len = max(10.0, float(self.boom_len_var.get()))
		bucket_len = max(10.0, float(self.bucket_len_var.get()))
		def objective(L: float) -> float:
			err = 0.0
			for (stick_ang, bucket_ang, dist) in self.stick_measurements:
				pred = self._distance_model(boom_len, L, bucket_len, self.boom_angle, stick_ang, bucket_ang)
				d = pred - dist
				err += d * d
			return err
		L_est = self._golden_section_minimize(objective, 10.0, 500.0, tol=1e-2)
		self.stick_len_var.set(L_est)
		self.stick_len_solved = True
		self._append_log(f"Оценена длина рукояти: {L_est:.2f} px по {len(self.stick_measurements)} измерениям")

	def _solve_boom_length(self) -> None:
		if not self.boom_measurements or not (self.bucket_len_solved and self.stick_len_solved):
			return
		# Fit boom length with measured boom, stick, bucket angles
		stick_len = max(10.0, float(self.stick_len_var.get()))
		bucket_len = max(10.0, float(self.bucket_len_var.get()))
		def objective(L: float) -> float:
			err = 0.0
			for (boom_ang, stick_ang, bucket_ang, dist) in self.boom_measurements:
				pred = self._distance_model(L, stick_len, bucket_len, boom_ang, stick_ang, bucket_ang)
				d = pred - dist
				err += d * d
			return err
		L_est = self._golden_section_minimize(objective, 10.0, 600.0, tol=1e-2)
		self.boom_len_var.set(L_est)
		self.boom_len_solved = True
		self._append_log(f"Оценена длина стрелы: {L_est:.2f} px по {len(self.boom_measurements)} измерениям")


def main():
	root = tk.Tk()
	app = ExcavatorApp(root)
	root.mainloop()


if __name__ == "__main__":
	main()
