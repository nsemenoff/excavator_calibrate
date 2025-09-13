import math

# Coordinate system:
# - Origin at the turret pivot (boom base), x to the right, y up
# - Angles in radians, 0 along +x, positive counter-clockwise


def clamp(value: float, min_value: float, max_value: float) -> float:
	if value < min_value:
		return min_value
	if value > max_value:
		return max_value
	return value


def forward_kinematics(boom_len: float, stick_len: float, bucket_len: float,
						  boom_angle: float, stick_angle: float, bucket_angle: float):
	"""Compute joint world coords and bucket tip for given link lengths and joint angles.

	Angles are absolute with respect to world frame for simplicity.
	Returns tuple: ((x_boom_end, y_boom_end), (x_stick_end, y_stick_end), (x_bucket_tip, y_bucket_tip))
	"""
	boom_end_x = boom_len * math.cos(boom_angle)
	boom_end_y = boom_len * math.sin(boom_angle)

	stick_world_angle = stick_angle
	stick_end_x = boom_end_x + stick_len * math.cos(stick_world_angle)
	stick_end_y = boom_end_y + stick_len * math.sin(stick_world_angle)

	bucket_world_angle = bucket_angle
	bucket_tip_x = stick_end_x + bucket_len * math.cos(bucket_world_angle)
	bucket_tip_y = stick_end_y + bucket_len * math.sin(bucket_world_angle)

	return (boom_end_x, boom_end_y), (stick_end_x, stick_end_y), (bucket_tip_x, bucket_tip_y)


def to_degrees(radians_value: float) -> float:
	return radians_value * 180.0 / math.pi


def to_radians(degrees_value: float) -> float:
	return degrees_value * math.pi / 180.0
