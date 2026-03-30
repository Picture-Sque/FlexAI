import time
import random
import numpy as np
from utils import calculate_angle

# ==========================================
# PARENT CLASS: THE BRAIN 🧠
# ==========================================
class Exercise:
    def __init__(self, name):
        self.name = name
        self.reps = 0
        self.game_over = False 
        
        self.start_time = 0
        self.rep_durations = [] 
        self.baseline_speed = 0
        
        self.fatigue_warning = 1.3  # Yellow
        self.fatigue_failure = 1.8  # Red

    def start_rep_timer(self):
        self.start_time = time.time()

    def stop_rep_timer(self):
        end_time = time.time()
        duration = end_time - self.start_time
        if duration < 0.1: duration = 0.1
        self.rep_durations.append(duration)
        return duration

    def get_fatigue_level(self, current_duration):
        if self.reps <= 3:
            self.baseline_speed = sum(self.rep_durations) / len(self.rep_durations)
            return 0 
        else:
            yellow_limit = self.baseline_speed * self.fatigue_warning
            red_limit = self.baseline_speed * self.fatigue_failure
            
            if current_duration > red_limit:
                return 2 
            elif current_duration > yellow_limit:
                return 1 
            else:
                return 0 

# ==========================================
# CHILD CLASS 1: SQUAT 🏋️‍♂️ (BOTH LEGS TRACKED)
# ==========================================
class Squat(Exercise):
    def __init__(self):
        super().__init__("Squat")
        self.stage = "UP"
        self.last_speech_time = 0
        self.speech_cooldown = 5.0 
        
        self.phrases_bad_back = [
            "You are leaning too far forward. Please straighten your back.",
            "Your chest is dropping down. Keep your chest lifted up."
        ]
        # CHEAT: Knees caving inward (valgus)
        self.phrases_knees_caving = [
            "Your knees are caving inward. Push them out over your toes.",
            "Keep your knees in line with your feet. Don't let them collapse.",
            "Drive your knees outward. Inward collapse can cause injury."
        ]
        # CHEAT: Asymmetric squat (one leg doing more work)
        self.phrases_asymmetric = [
            "Your squat is uneven. Distribute weight equally on both legs.",
            "One leg is bending more than the other. Keep it balanced."
        ]
        self.phrases_push = [
            "You are slowing down. Come on, push through the pain!",
            "Don't give up now. Maintain your speed!"
        ]
        self.phrases_stop = "Severe fatigue detected. Returning to main menu."

    def process(self, landmarks):
        feedback = None
        rep_complete = False
        current_time = time.time()
        
        if isinstance(landmarks, (int, float)):
            knee_angle = landmarks
            back_angle = 100
        else:
            # --- TRACK BOTH SIDES ---
            l_shoulder = landmarks['LEFT_SHOULDER']
            l_hip = landmarks['LEFT_HIP']
            l_knee = landmarks['LEFT_KNEE']
            l_ankle = landmarks['LEFT_ANKLE']

            r_shoulder = landmarks['RIGHT_SHOULDER']
            r_hip = landmarks['RIGHT_HIP']
            r_knee = landmarks['RIGHT_KNEE']
            r_ankle = landmarks['RIGHT_ANKLE']

            # Both knee angles
            l_knee_angle = calculate_angle(l_hip, l_knee, l_ankle)
            r_knee_angle = calculate_angle(r_hip, r_knee, r_ankle)
            knee_angle = (l_knee_angle + r_knee_angle) / 2.0

            # Back angle (average both sides)
            l_back = calculate_angle(l_shoulder, l_hip, l_knee)
            r_back = calculate_angle(r_shoulder, r_hip, r_knee)
            back_angle = (l_back + r_back) / 2.0

            # --- CHEAT: Knee valgus (knees caving inward) ---
            # If knees are closer together than ankles, knees are caving
            knee_width = abs(l_knee[0] - r_knee[0])
            ankle_width = abs(l_ankle[0] - r_ankle[0])
            if knee_angle < 130 and knee_width < (ankle_width * 0.7):
                if (current_time - self.last_speech_time) > self.speech_cooldown:
                    feedback = random.choice(self.phrases_knees_caving)
                    self.last_speech_time = current_time

            # --- CHEAT: Asymmetric squat ---
            if abs(l_knee_angle - r_knee_angle) > 25:
                if (current_time - self.last_speech_time) > self.speech_cooldown:
                    feedback = random.choice(self.phrases_asymmetric)
                    self.last_speech_time = current_time

        # CHEAT: Bad back (leaning forward)
        if knee_angle < 120 and back_angle < 60:
            if (current_time - self.last_speech_time) > self.speech_cooldown:
                feedback = random.choice(self.phrases_bad_back)
                self.last_speech_time = current_time

        # --- REP LOGIC (uses average of both knees) ---
        if knee_angle < 90:
            if self.stage == "UP":
                self.stage = "DOWN"
                self.start_rep_timer()
        
        if knee_angle > 160:
            if self.stage == "DOWN":
                self.stage = "UP"
                duration = self.stop_rep_timer()
                fatigue_level = self.get_fatigue_level(duration)
                self.reps += 1
                
                if fatigue_level == 2:
                    feedback = self.phrases_stop
                    self.game_over = True 
                else:
                    feedback = f"{self.reps}. {random.choice(self.phrases_push)}" if fatigue_level == 1 else str(self.reps)
                rep_complete = True

        return rep_complete, feedback, knee_angle

# ==========================================
# CHILD CLASS 2: BICEP CURL 💪 (DYNAMIC ARM DETECTION)# ==========================================
class BicepCurl(Exercise):
    def __init__(self):
        super().__init__("Bicep Curl")
        self.stage = "DOWN"
        
        # Tracks which arm is currently doing the rep ('LEFT' or 'RIGHT')
        self.active_arm = None 
        self.cheated_this_rep = False 
        
        self.phrases_push = [
            "Lift it all the way up. Don't stop now!",
            "You are getting tired, but stay strong. Keep curling!",
            "Focus on the squeeze. Do not let the weight drop."
        ]
        
        self.phrases_swing = [
            "Do not swing your elbow. Keep it fixed at your side.",
            "You are using your shoulder. Focus only on the bicep.",
            "Stop moving your upper arm. Lock your elbow in place."
        ]

        # CHEAT: Half rep (not curling fully)
        self.phrases_half_rep = [
            "Curl all the way up. Squeeze at the top.",
            "That's a half rep. Bring the weight up fully.",
            "Full range of motion. Don't cut the curl short."
        ]
        
        self.phrases_stop = "Severe fatigue detected. Returning to main menu."
        
        self.last_speech_time = 0
        self.speech_cooldown = 4.0

        # Track lowest angle per rep for half-rep detection
        self.lowest_elbow_angle = 180

    def process(self, landmarks):
        feedback = None
        rep_complete = False
        current_time = time.time()
        
        if isinstance(landmarks, (int, float)):
            # Terminal mock
            l_elbow_angle = landmarks
            r_elbow_angle = 180
            l_shoulder_angle = 10 
            r_shoulder_angle = 10
        else:
            # 1. EXTRACT BOTH ARMS
            l_shoulder = landmarks['LEFT_SHOULDER']
            l_elbow = landmarks['LEFT_ELBOW']
            l_wrist = landmarks['LEFT_WRIST']
            l_hip = landmarks['LEFT_HIP'] 
            
            r_shoulder = landmarks['RIGHT_SHOULDER']
            r_elbow = landmarks['RIGHT_ELBOW']
            r_wrist = landmarks['RIGHT_WRIST']
            r_hip = landmarks['RIGHT_HIP'] 
            
            # 2. CALCULATE ALL ANGLES
            l_elbow_angle = calculate_angle(l_shoulder, l_elbow, l_wrist)
            r_elbow_angle = calculate_angle(r_shoulder, r_elbow, r_wrist)
            
            l_shoulder_angle = calculate_angle(l_hip, l_shoulder, l_elbow)
            r_shoulder_angle = calculate_angle(r_hip, r_shoulder, r_elbow)
            
        display_angle = 180 # What shows up on the OpenCV screen

        # ==========================================
        # STAGE: DOWN (Waiting for a rep to start)
        # ==========================================
        if self.stage == "DOWN":
            # Show the angle of whichever arm is bending the most
            display_angle = min(l_elbow_angle, r_elbow_angle)
            
            # Did the Left arm start curling?
            if l_elbow_angle < 50:
                self.active_arm = 'LEFT'
                self.stage = "UP"
                self.cheated_this_rep = False
                self.start_rep_timer()
                print(f" -> {self.name} UP (Left Arm)")
                
            # Did the Right arm start curling?
            elif r_elbow_angle < 50:
                self.active_arm = 'RIGHT'
                self.stage = "UP"
                self.cheated_this_rep = False
                self.start_rep_timer()
                print(f" -> {self.name} UP (Right Arm)")

        # ==========================================
        # STAGE: UP (Currently tracking an active rep)
        # ==========================================
        elif self.stage == "UP":
            
            # Lock the logic to the arm that is currently curling
            if self.active_arm == 'LEFT':
                display_angle = l_elbow_angle
                current_shoulder_angle = l_shoulder_angle
            else:
                display_angle = r_elbow_angle
                current_shoulder_angle = r_shoulder_angle
            
            # 1. CHEAT DETECTION (For the active arm only)
            if current_shoulder_angle > 30:
                self.cheated_this_rep = True 
                if (current_time - self.last_speech_time) > self.speech_cooldown:
                    feedback = random.choice(self.phrases_swing)
                    self.last_speech_time = current_time
                    print(f" -> COACH: {feedback}") 

            # 2. REP COMPLETION (Waiting for the active arm to go back down)
            if display_angle > 160:
                self.stage = "DOWN"
                duration = self.stop_rep_timer()
                
                # Validation check
                if self.cheated_this_rep:
                    print(f" -> INVALID REP ({self.active_arm} arm swung)")
                    if feedback is None:
                        feedback = "Rep not counted. Lock your elbow."
                    self.cheated_this_rep = False
                else:
                    # Clean rep
                    fatigue_level = self.get_fatigue_level(duration)
                    self.reps += 1
                    
                    rep_feedback = "" 
                    if fatigue_level == 2:
                        rep_feedback = self.phrases_stop
                        self.game_over = True 
                        print(f" -> FATIGUE WARNING (Rep {self.reps})")
                    else:
                        if fatigue_level == 1:
                            rep_feedback = f"{self.reps}. {random.choice(self.phrases_push)}"
                        else:
                            rep_feedback = str(self.reps)
                        print(f" -> DOWN (Rep {self.reps} - {self.active_arm})")
                    
                    if feedback is None:
                        feedback = rep_feedback
                # Reset half-rep tracker
                self.lowest_elbow_angle = 180
                rep_complete = True
                self.active_arm = None # Unlock the arm for the next rep

        return rep_complete, feedback, display_angle

# ==========================================
# CHILD CLASS 3: JUMPING JACKS 🏃‍♂️ (STRICT ANTI-CHEAT)
# ==========================================
class JumpingJacks(Exercise):
    def __init__(self):
        super().__init__("Jumping Jacks")
        self.stage = "DOWN"
        
        # New targeted audio warnings
        self.phrases_lazy_legs = [
            "Jump symmetrically! Both feet must move.",
            "Don't lean! Keep your body centered when jumping."
        ]
        self.phrases_bent_knees = [
            "Keep your legs straight!",
            "Do not bend your knees too much."
        ]
        self.phrases_push = [
            "Keep the rhythm going! Great job.",
            "You're doing great, keep that heart rate up!"
        ]
        self.phrases_stop = "Severe fatigue detected. Returning to main menu."
        
        self.last_speech_time = 0
        self.speech_cooldown = 3.0

    def process(self, landmarks):
        feedback = None
        rep_complete = False
        current_time = time.time()
        
        if isinstance(landmarks, (int, float)):
            # Terminal simulation mock variables
            arm_angle = landmarks
            is_wide_stance = True if landmarks > 140 else False
            is_symmetric = True
            is_narrow_stance = True if landmarks < 60 else False
            l_knee_angle = 180
            r_knee_angle = 180
        else:
            # 1. GET ALL JOINTS
            l_shoulder = landmarks['LEFT_SHOULDER']
            r_shoulder = landmarks['RIGHT_SHOULDER']
            l_wrist = landmarks['LEFT_WRIST']
            r_wrist = landmarks['RIGHT_WRIST']
            
            l_hip = landmarks['LEFT_HIP']
            r_hip = landmarks['RIGHT_HIP']
            
            l_knee = landmarks['LEFT_KNEE']
            r_knee = landmarks['RIGHT_KNEE']
            l_ankle = landmarks['LEFT_ANKLE']
            r_ankle = landmarks['RIGHT_ANKLE']
            
            # 2. CALCULATE ARM & KNEE ANGLES (BOTH ARMS)
            l_arm_angle = calculate_angle(l_hip, l_shoulder, l_wrist)
            r_arm_angle = calculate_angle(r_hip, r_shoulder, r_wrist)
            arm_angle = (l_arm_angle + r_arm_angle) / 2.0
            
            # Knee straightness (Should be near 180)
            l_knee_angle = calculate_angle(l_hip, l_knee, l_ankle)
            r_knee_angle = calculate_angle(r_hip, r_knee, r_ankle)
            
            # 3. SPATIAL SYMMETRY CHECK (The One-Leg Cheat Fix)
            # x-coordinates are at index 0. We measure distances across the screen.
            shoulder_width = abs(l_shoulder[0] - r_shoulder[0])
            if shoulder_width < 0.05: shoulder_width = 0.05 # Prevent glitch if turned sideways
            
            ankle_width = abs(l_ankle[0] - r_ankle[0])
            
            # Find the midpoint of the hips and the midpoint of the ankles
            hip_center_x = (l_hip[0] + r_hip[0]) / 2.0
            ankle_center_x = (l_ankle[0] + r_ankle[0]) / 2.0
            
            # Calculate how far off-center the feet are compared to the torso
            symmetry_offset = abs(hip_center_x - ankle_center_x)
            
            # Strict Boolean Triggers
            is_wide_stance = ankle_width > (shoulder_width * 1.5) # Feet must be wider than shoulders
            is_narrow_stance = ankle_width < (shoulder_width * 1.2) # Feet must come back in
            is_symmetric = symmetry_offset < (shoulder_width * 0.5) # Center of gravity must stay balanced

        # 4. CHEAT DETECTION
        
        # A. Bent Knees check
        if l_knee_angle < 150 or r_knee_angle < 150:
            if (current_time - self.last_speech_time) > self.speech_cooldown:
                feedback = random.choice(self.phrases_bent_knees)
                self.last_speech_time = current_time

        # B. One-Leg / Asymmetrical Jump Check
        elif arm_angle > 140 and is_wide_stance and not is_symmetric:
            if (current_time - self.last_speech_time) > self.speech_cooldown:
                feedback = random.choice(self.phrases_lazy_legs)
                self.last_speech_time = current_time

        # 5. REP LOGIC 
        
        # JUMPING OUT (Going UP)
        # ALL conditions must be met: Arms high, legs wide, balanced center, knees straight
        if arm_angle > 140 and is_wide_stance and is_symmetric and l_knee_angle > 150 and r_knee_angle > 150:
            if self.stage == "DOWN":
                self.stage = "UP"
                self.start_rep_timer()
                
        # JUMPING IN (Going DOWN & Counting Rep)
        # Arms must drop and legs must come back close together
        if arm_angle < 60 and is_narrow_stance:
            if self.stage == "UP":
                self.stage = "DOWN"
                
                duration = self.stop_rep_timer()
                fatigue_level = self.get_fatigue_level(duration)
                
                self.reps += 1
                
                if fatigue_level == 2:
                    feedback = self.phrases_stop
                    self.game_over = True 
                else:
                    if fatigue_level == 1:
                        feedback = f"{self.reps}. {random.choice(self.phrases_push)}"
                    else:
                        feedback = str(self.reps)
                
                rep_complete = True

        return rep_complete, feedback, arm_angle

# ==========================================
# CHILD CLASS 4: SHOULDER PRESS 🏋️
# ==========================================
# HOW IT WORKS:
#   Camera View: FRONT facing
#   Primary Angle: Elbow angle (shoulder → elbow → wrist)
#   Rep Logic: Arms bent (DOWN) → Arms extended overhead (UP)
#
# CHEAT DETECTION:
#   1. ASYMMETRIC PRESSING - Left and right elbow angles differ by >25°
#      → User is pressing unevenly, dominant arm doing more work.
#   2. INCOMPLETE EXTENSION - Arms don't fully straighten at the top (>160°)
#      → User cuts the rep short to avoid the hardest part.
#   3. LEANING BACK - Shoulder-hip-knee angle becomes too small (<160°)
#      → User arches their back to use momentum instead of shoulder strength.
#   4. ELBOWS FLARING OUT - Tracked via wrist position relative to shoulder
#      → Bad shoulder health; elbows should stay in front of the body.
# ==========================================
class ShoulderPress(Exercise):
    def __init__(self):
        super().__init__("Shoulder Press")
        self.stage = "DOWN"
        self.last_speech_time = 0
        self.speech_cooldown = 4.0

        # CHEAT: Asymmetric pressing (one arm lagging)
        self.phrases_asymmetric = [
            "Your arms are uneven. Press both sides equally.",
            "One arm is lagging behind. Focus on pressing symmetrically.",
            "Balance your press. Both arms should move together."
        ]
        # CHEAT: Not fully extending arms at the top
        self.phrases_partial_rep = [
            "Extend your arms fully at the top. Don't cut the rep short.",
            "Push all the way up. Lock out your elbows at the top.",
            "You're doing half reps. Straighten your arms completely."
        ]
        # CHEAT: Leaning back (using spine momentum)
        self.phrases_leaning_back = [
            "You are leaning back. Keep your torso upright.",
            "Stop arching your back. Engage your core and press straight up.",
            "Your back is bending. Stand tall and press with your shoulders."
        ]
        self.phrases_push = [
            "You're slowing down. Keep pressing strong!",
            "Don't quit now. Drive those arms overhead!",
            "Stay focused. Maintain your rhythm!"
        ]
        self.phrases_stop = "Severe fatigue detected. Returning to main menu."

    def process(self, landmarks):
        feedback = None
        rep_complete = False
        current_time = time.time()

        if isinstance(landmarks, (int, float)):
            l_elbow_angle = landmarks
            r_elbow_angle = landmarks
            back_angle = 175
        else:
            # --- EXTRACT ALL JOINTS ---
            l_shoulder = landmarks['LEFT_SHOULDER']
            l_elbow = landmarks['LEFT_ELBOW']
            l_wrist = landmarks['LEFT_WRIST']
            l_hip = landmarks['LEFT_HIP']
            l_knee = landmarks['LEFT_KNEE']

            r_shoulder = landmarks['RIGHT_SHOULDER']
            r_elbow = landmarks['RIGHT_ELBOW']
            r_wrist = landmarks['RIGHT_WRIST']

            # --- PRIMARY ANGLES ---
            l_elbow_angle = calculate_angle(l_shoulder, l_elbow, l_wrist)
            r_elbow_angle = calculate_angle(r_shoulder, r_elbow, r_wrist)

            # --- CHEAT DETECTION ANGLE ---
            # Back angle: shoulder → hip → knee (should be ~180 = upright)
            back_angle = calculate_angle(l_shoulder, l_hip, l_knee)

        # Use average elbow angle for rep tracking
        avg_elbow_angle = (l_elbow_angle + r_elbow_angle) / 2.0

        # --- CHEAT DETECTION ---

        # 1. LEANING BACK (most dangerous cheat - injury risk)
        if back_angle < 160:
            if (current_time - self.last_speech_time) > self.speech_cooldown:
                feedback = random.choice(self.phrases_leaning_back)
                self.last_speech_time = current_time

        # 2. ASYMMETRIC PRESSING (one arm doing more work)
        elif abs(l_elbow_angle - r_elbow_angle) > 25:
            if (current_time - self.last_speech_time) > self.speech_cooldown:
                feedback = random.choice(self.phrases_asymmetric)
                self.last_speech_time = current_time

        # --- REP LOGIC ---

        # Going UP (arms extending overhead)
        if avg_elbow_angle > 160:
            if self.stage == "DOWN":
                self.stage = "UP"
                self.start_rep_timer()

        # Going DOWN (arms bending back)
        if avg_elbow_angle < 90:
            if self.stage == "UP":
                self.stage = "DOWN"
                duration = self.stop_rep_timer()
                fatigue_level = self.get_fatigue_level(duration)
                self.reps += 1

                if fatigue_level == 2:
                    feedback = self.phrases_stop
                    self.game_over = True
                else:
                    if fatigue_level == 1:
                        feedback = f"{self.reps}. {random.choice(self.phrases_push)}"
                    else:
                        feedback = str(self.reps)
                rep_complete = True

        return rep_complete, feedback, avg_elbow_angle


# ==========================================
# CHILD CLASS 4: LUNGE 🦵 (THIGH SPLIT ANTI-CHEAT)
# ==========================================
class Lunge(Exercise):
    def __init__(self):
        super().__init__("Lunge")
        self.stage = "UP"
        
        self.phrases_leaning = [
            "Keep your chest up! Do not lean forward.",
            "Straighten your back. Your torso is dropping."
        ]
        
        self.phrases_squatting = [
            "Step one foot back! Your stance is too narrow.",
            "You are squatting! Split your feet apart for a lunge."
        ]
        
        self.phrases_push = [
            "Great depth! Keep pushing.",
            "You are doing great, keep your balance!",
            "Feel the burn! Don't stop now."
        ]
        
        self.phrases_stop = "Severe fatigue detected. Returning to main menu."
        
        self.last_speech_time = 0
        self.speech_cooldown = 4.0
    def process(self, landmarks):
        feedback = None
        rep_complete = False
        current_time = time.time()
        
        if isinstance(landmarks, (int, float)):
            # Terminal simulation mock variables
            knee_angle = landmarks
            torso_angle = 180 
            is_lunging_stance = True
        else:
            # 1. GET COORDINATES
            shoulder = landmarks['LEFT_SHOULDER']
            hip = landmarks['LEFT_HIP']
            
            l_knee = landmarks['LEFT_KNEE']
            r_knee = landmarks['RIGHT_KNEE']
            l_ankle = landmarks['LEFT_ANKLE']
            
            # 2. CALCULATE ANGLES
            knee_angle = calculate_angle(hip, l_knee, l_ankle)
            torso_angle = calculate_angle(shoulder, hip, l_knee)
            
            # 3. THIGH SPLIT CHECK (The Squat Fix)
            # We measure the angle between the left knee, the hip, and the right knee.
            thigh_split_angle = calculate_angle(l_knee, hip, r_knee)
            
            # If the angle between the thighs is greater than 35 degrees, it's a valid lunge split.
            is_lunging_stance = thigh_split_angle > 35

        # 4. CHEAT DETECTION
        
        # A. Squatting instead of Lunging
        if knee_angle < 130 and not is_lunging_stance:
            if (current_time - self.last_speech_time) > self.speech_cooldown:
                feedback = random.choice(self.phrases_squatting)
                self.last_speech_time = current_time
                print(f" -> COACH: {feedback}")

        # B. Leaning Chest Forward
        elif torso_angle < 140:
            if (current_time - self.last_speech_time) > self.speech_cooldown:
                feedback = random.choice(self.phrases_leaning)
                self.last_speech_time = current_time
                print(f" -> COACH: {feedback}")

        # 5. REP LOGIC
        # Going DOWN into the lunge
        if knee_angle < 100 and is_lunging_stance:  
            if self.stage == "UP":
                self.stage = "DOWN"
                self.start_rep_timer()
                print(f" -> {self.name} DOWN")
                
        # Standing back UP
        if knee_angle > 160: 
            if self.stage == "DOWN":
                self.stage = "UP"
                
                duration = self.stop_rep_timer()
                fatigue_level = self.get_fatigue_level(duration)
                
                self.reps += 1
                rep_feedback = ""
                
                if fatigue_level == 2:
                    rep_feedback = self.phrases_stop
                    self.game_over = True 
                    print(f" -> FATIGUE WARNING (Rep {self.reps})")
                else:
                    if fatigue_level == 1:
                        rep_feedback = f"{self.reps}. {random.choice(self.phrases_push)}"
                    else:
                        rep_feedback = str(self.reps)
                    print(f" -> UP (Rep {self.reps})")
                
                if feedback is None:
                    feedback = rep_feedback
                
                rep_complete = True

        return rep_complete, feedback, knee_angle

class PushUp(Exercise):
    def __init__(self):
        super().__init__("Push-Up")
        self.stage = "UP"
        self.last_speech_time = 0
        self.speech_cooldown = 4.0
        
        self.phrases_sagging = ["Your hips are sagging. Keep your body straight.", "Don't let your hips drop toward the floor."]
        self.phrases_piking = ["Your butt is too high. Lower your hips.", "Keep your body in a straight line, don't pike."]
        self.phrases_push = ["Great job, keep pushing!", "Strong reps, keep your core tight."]
        self.phrases_stop = "Severe fatigue detected. Returning to main menu."

    def process(self, landmarks):
        feedback = None
        rep_complete = False
        current_time = time.time()
        
        if isinstance(landmarks, (int, float)):
            elbow_angle, body_angle = landmarks, 180
        else:
            shoulder, elbow, wrist = landmarks['LEFT_SHOULDER'], landmarks['LEFT_ELBOW'], landmarks['LEFT_WRIST']
            hip, ankle = landmarks['LEFT_HIP'], landmarks['LEFT_ANKLE']
            elbow_angle = calculate_angle(shoulder, elbow, wrist)
            body_angle = calculate_angle(shoulder, hip, ankle)
            
        if body_angle < 155:
            if (current_time - self.last_speech_time) > self.speech_cooldown:
                feedback = random.choice(self.phrases_piking)
                self.last_speech_time = current_time

        if elbow_angle < 90:
            if self.stage == "UP":
                self.stage = "DOWN"
                self.start_rep_timer()
                
        if elbow_angle > 160:
            if self.stage == "DOWN":
                self.stage = "UP"
                duration = self.stop_rep_timer()
                fatigue_level = self.get_fatigue_level(duration)
                self.reps += 1
                if fatigue_level == 2:
                    feedback = self.phrases_stop
                    self.game_over = True
                else:
                    feedback = f"{self.reps}. {random.choice(self.phrases_push)}" if fatigue_level == 1 else str(self.reps)
                rep_complete = True
                
        return rep_complete, feedback, elbow_angle

class HighKnees(Exercise):
    def __init__(self):
        super().__init__("High Knees")
        self.stage = "DOWN"
        self.last_speech_time = 0
        self.speech_cooldown = 3.0
        self.active_leg = None
        self.phrases_leaning = ["Don't lean backward.", "Keep your torso upright."]
        self.phrases_push = ["Keep the pace!", "Good rhythm, keep going."]
        self.phrases_stop = "Severe fatigue detected. Returning to main menu."

    def process(self, landmarks):
        feedback = None
        rep_complete = False
        current_time = time.time()
        
        if isinstance(landmarks, (int, float)):
            l_hip_angle, r_hip_angle, torso_angle = landmarks, landmarks, 180
        else:
            l_shoulder, r_shoulder = landmarks['LEFT_SHOULDER'], landmarks['RIGHT_SHOULDER']
            l_hip, r_hip = landmarks['LEFT_HIP'], landmarks['RIGHT_HIP']
            l_knee, r_knee = landmarks['LEFT_KNEE'], landmarks['RIGHT_KNEE']
            l_ankle = landmarks['LEFT_ANKLE']
            
            l_hip_angle = calculate_angle(l_shoulder, l_hip, l_knee)
            r_hip_angle = calculate_angle(r_shoulder, r_hip, r_knee)
            torso_angle = calculate_angle(l_shoulder, l_hip, l_ankle)
            
        display_angle = min(l_hip_angle, r_hip_angle)

        if torso_angle < 155:
            if (current_time - self.last_speech_time) > self.speech_cooldown:
                feedback = random.choice(self.phrases_leaning)
                self.last_speech_time = current_time

        if self.stage == "DOWN":
            if l_hip_angle < 80 and self.active_leg != 'LEFT':
                self.active_leg, self.stage = 'LEFT', "UP"
                self.start_rep_timer()
            elif r_hip_angle < 80 and self.active_leg != 'RIGHT':
                self.active_leg, self.stage = 'RIGHT', "UP"
                self.start_rep_timer()
        elif self.stage == "UP":
            if (self.active_leg == 'LEFT' and l_hip_angle > 140) or (self.active_leg == 'RIGHT' and r_hip_angle > 140):
                self.stage = "DOWN"
                duration = self.stop_rep_timer()
                fatigue_level = self.get_fatigue_level(duration)
                self.reps += 1
                if fatigue_level == 2:
                    feedback = self.phrases_stop
                    self.game_over = True
                else:
                    feedback = f"{self.reps}. {random.choice(self.phrases_push)}" if fatigue_level == 1 else str(self.reps)
                rep_complete = True
                
        return rep_complete, feedback, display_angle

class LateralRaise(Exercise):
    def __init__(self):
        super().__init__("Lateral Raise")
        self.stage = "DOWN"
        self.last_speech_time = 0
        self.speech_cooldown = 4.0
        self.phrases_bent = ["Keep your arms straighter.", "Your elbows are bent too much."]
        self.phrases_asymmetric = ["Raise both arms evenly.", "Your arms are uneven."]
        self.phrases_push = ["Good form, keep raising!", "Feel the burn in your shoulders."]
        self.phrases_stop = "Severe fatigue detected. Returning to main menu."

    def process(self, landmarks):
        feedback = None
        rep_complete = False
        current_time = time.time()
        
        if isinstance(landmarks, (int, float)):
            shoulder_angle, elbow_angle, asym = landmarks, 180, 0
        else:
            l_shoulder, r_shoulder = landmarks['LEFT_SHOULDER'], landmarks['RIGHT_SHOULDER']
            l_elbow, r_elbow = landmarks['LEFT_ELBOW'], landmarks['RIGHT_ELBOW']
            l_wrist, r_wrist = landmarks['LEFT_WRIST'], landmarks['RIGHT_WRIST']
            l_hip, r_hip = landmarks['LEFT_HIP'], landmarks['RIGHT_HIP']
            
            l_shoulder_angle = calculate_angle(l_hip, l_shoulder, l_elbow)
            r_shoulder_angle = calculate_angle(r_hip, r_shoulder, r_elbow)
            shoulder_angle = (l_shoulder_angle + r_shoulder_angle) / 2.0
            
            l_elbow_angle = calculate_angle(l_shoulder, l_elbow, l_wrist)
            r_elbow_angle = calculate_angle(r_shoulder, r_elbow, r_wrist)
            elbow_angle = (l_elbow_angle + r_elbow_angle) / 2.0
            
            asym = abs(l_shoulder_angle - r_shoulder_angle)
            
        if elbow_angle < 140:
            if (current_time - self.last_speech_time) > self.speech_cooldown:
                feedback = random.choice(self.phrases_bent)
                self.last_speech_time = current_time
        elif asym > 25:
            if (current_time - self.last_speech_time) > self.speech_cooldown:
                feedback = random.choice(self.phrases_asymmetric)
                self.last_speech_time = current_time

        if shoulder_angle > 75:
            if self.stage == "DOWN":
                self.stage = "UP"
                self.start_rep_timer()
                
        if shoulder_angle < 30:
            if self.stage == "UP":
                self.stage = "DOWN"
                duration = self.stop_rep_timer()
                fatigue_level = self.get_fatigue_level(duration)
                self.reps += 1
                if fatigue_level == 2:
                    feedback = self.phrases_stop
                    self.game_over = True
                else:
                    feedback = f"{self.reps}. {random.choice(self.phrases_push)}" if fatigue_level == 1 else str(self.reps)
                rep_complete = True
                
        return rep_complete, feedback, shoulder_angle

