"""
Flask Web Application for AI Personal Trainer.
Premium dark-themed dashboard with workout history, analytics, and exercise management.
"""
import subprocess
import sys
import json
import os
from groq import Groq
import threading
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, jsonify, session, flash, Response
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
import database as db

load_dotenv()

app = Flask(__name__)
app.secret_key = 'super_secret_key_for_flex_ai_trainer'

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login', next=request.url))
        return f(*args, **kwargs)
    return decorated_function

# ==========================================
# GLOBAL STATE
# ==========================================
ACTIVE_SESSIONS = {}

# ==========================================
# EXERCISE DATA (metadata for UI)
# ==========================================
EXERCISES = {
    'squat': {
        'id': 'squat',
        'name': 'Squat',
        'class_name': 'Squat',
        'muscle_group': 'Legs & Glutes',
        'difficulty': 'Beginner',
        'camera_view': 'Side',
        'image': 'squat.png',
        'color': '#7c3aed',
        'description': 'A compound lower body exercise that targets your quadriceps, hamstrings, and glutes.',
        'instructions': [
            'Stand with your left side facing the camera',
            'Place feet shoulder-width apart',
            'Keep your chest up and back straight',
            'Bend your knees and lower your hips as if sitting in a chair',
            'Go down until thighs are parallel to the floor (knee angle ~90°)',
            'Push through your heels to stand back up'
        ],
        'avoid': [
            'Letting your knees cave inward',
            'Leaning too far forward',
            'Not going deep enough',
            'Lifting heels off the ground'
        ],
        'tracking_info': 'We track your knee angle and back angle from the side view to ensure proper squat depth and posture.',
        'target_angle': 'Knee angle: aim for 90° at the bottom',
        'demo_video': 'YaXPRqUwItQ'
    },
    'bicep_curl': {
        'id': 'bicep_curl',
        'name': 'Bicep Curl',
        'class_name': 'BicepCurl',
        'muscle_group': 'Biceps',
        'difficulty': 'Beginner',
        'camera_view': 'Side',
        'image': 'bicep_curl.png',
        'color': '#06b6d4',
        'description': 'An isolation exercise that targets your biceps. Stand sideways to the camera and curl with the arm closest to it.',
        'instructions': [
            'Stand with your left side facing the camera',
            'Hold the weight in your left hand, arm fully extended',
            'Keep your elbow pinned to your side throughout',
            'Curl the weight up by bending at the elbow',
            'Squeeze at the top when your hand is near your shoulder',
            'Slowly lower back down with control'
        ],
        'avoid': [
            'Swinging your elbow forward (using your shoulder)',
            'Not curling all the way up (half reps)',
            'Using momentum instead of controlled muscle contraction',
            'Moving your upper arm during the curl'
        ],
        'tracking_info': 'We track your elbow angle from the side view and monitor shoulder movement to detect swinging or using momentum.',
        'target_angle': 'Elbow angle: aim for <40° at the top of the curl',
        'demo_video': 'ykJmrZ5v0Oo'
    },
    'jumping_jacks': {
        'id': 'jumping_jacks',
        'name': 'Jumping Jacks',
        'class_name': 'JumpingJacks',
        'muscle_group': 'Full Body Cardio',
        'difficulty': 'Beginner',
        'camera_view': 'Front',
        'image': 'jumping_jacks.png',
        'color': '#10b981',
        'description': 'A full-body cardio exercise that raises your heart rate while working your entire body.',
        'instructions': [
            'Start standing with arms at your sides and feet together',
            'Jump out: spread your legs wide and raise arms overhead simultaneously',
            'Jump in: bring feet back together and arms to your sides',
            'Maintain a steady, rhythmic pace',
            'Keep your knees straight throughout the movement'
        ],
        'avoid': [
            'Bending your knees too much',
            'Jumping asymmetrically (one leg only)',
            'Not raising arms fully overhead',
            'Leaning to one side'
        ],
        'tracking_info': 'We track both arm angles, leg symmetry, knee straightness, and body center balance.',
        'target_angle': 'Arms: above 140° when spread, below 60° when closed',
        'demo_video': 'CWpmIW6l-YA'
    },
    'shoulder_press': {
        'id': 'shoulder_press',
        'name': 'Shoulder Press',
        'class_name': 'ShoulderPress',
        'muscle_group': 'Shoulders & Triceps',
        'difficulty': 'Intermediate',
        'camera_view': 'Front',
        'image': 'shoulder_press.png',
        'color': '#f59e0b',
        'description': 'An overhead pressing movement that builds shoulder strength and stability.',
        'instructions': [
            'Stand with feet shoulder-width apart',
            'Start with elbows bent at 90° at shoulder height',
            'Press both arms straight overhead simultaneously',
            'Fully extend your arms at the top',
            'Lower back to the starting position with control'
        ],
        'avoid': [
            'Leaning back (arching your spine)',
            'Pressing unevenly (one arm higher)',
            'Not fully extending at the top',
            'Using momentum to push the weight up'
        ],
        'tracking_info': 'We track both elbow angles for symmetry and your back angle to prevent dangerous leaning.',
        'target_angle': 'Elbow angle: >160° at top, <90° at bottom',
        'demo_video': 'qEwKCR5JCog'
    },
    'lunge': {
        'id': 'lunge',
        'name': 'Lunge',
        'class_name': 'Lunge',
        'muscle_group': 'Legs & Glutes',
        'difficulty': 'Intermediate',
        'camera_view': 'Side',
        'image': 'lunge.png',
        'color': '#ec4899',
        'description': 'A unilateral leg exercise that improves balance, coordination, and leg strength.',
        'instructions': [
            'Stand tall with feet hip-width apart',
            'Step forward with one leg',
            'Lower your hips until front knee is at ~90°',
            'Keep your torso upright throughout',
            'Push through your front heel to stand back up'
        ],
        'avoid': [
            'Letting your front knee go past your toes',
            'Leaning your torso too far forward',
            'Doing shallow lunges (not deep enough)',
            'Losing balance by not engaging your core'
        ],
        'tracking_info': 'We track your knee angle, torso lean, and detect if your knee goes past your toes.',
        'target_angle': 'Front knee: aim for 90° at the bottom',
        'demo_video': 'QOVaHwm-Q6U'
    },
    'push_up': {
        'id': 'push_up',
        'name': 'Push-Up',
        'class_name': 'PushUp',
        'muscle_group': 'Chest, Shoulders & Triceps',
        'difficulty': 'Intermediate',
        'camera_view': 'Side',
        'image': 'push_up.png',
        'color': '#ef4444',
        'description': 'The king of bodyweight exercises. Builds pushing strength across your entire upper body.',
        'instructions': [
            'Start in a plank position with arms straight',
            'Keep your body in a straight line from head to heels',
            'Lower yourself by bending your elbows',
            'Go down until your chest nearly touches the floor',
            'Push back up to full arm extension'
        ],
        'avoid': [
            'Letting your hips sag toward the floor',
            'Piking your hips up (butt in the air)',
            'Doing half reps (not going low enough)',
            'Flaring elbows out to the sides'
        ],
        'tracking_info': 'We track your elbow angle and body line (shoulder-hip-ankle) to detect sagging or piking.',
        'target_angle': 'Elbow angle: <90° at the bottom, body line: ~180° (straight)',
        'demo_video': 'IODxDxX7oi4'
    },
    'high_knees': {
        'id': 'high_knees',
        'name': 'High Knees',
        'class_name': 'HighKnees',
        'muscle_group': 'Core & Cardio',
        'difficulty': 'Intermediate',
        'camera_view': 'Front',
        'image': 'high_knees.png',
        'color': '#14b8a6',
        'description': 'An explosive cardio exercise that strengthens your hip flexors and core while elevating heart rate.',
        'instructions': [
            'Stand tall with feet hip-width apart',
            'Drive one knee up to hip level',
            'Alternate legs rapidly: left, right, left, right',
            'Keep your torso upright (don\'t lean back)',
            'Pump your arms in rhythm with your legs'
        ],
        'avoid': [
            'Not raising knees high enough (below hip level)',
            'Leaning backward to fake knee height',
            'Only lifting one leg repeatedly',
            'Going too slowly (maintain cardio pace)'
        ],
        'tracking_info': 'We track both hip angles, leg alternation, and torso lean. Every 2 knee raises = 1 rep.',
        'target_angle': 'Hip angle: <70° when knee is raised',
        'demo_video': '0X0Q8wKLEfo'
    },
    'lateral_raise': {
        'id': 'lateral_raise',
        'name': 'Lateral Raise',
        'class_name': 'LateralRaise',
        'muscle_group': 'Shoulders (Deltoids)',
        'difficulty': 'Beginner',
        'camera_view': 'Front',
        'image': 'lateral_raise.png',
        'color': '#8b5cf6',
        'description': 'An isolation exercise that sculpts and strengthens the side deltoid muscles for broader shoulders.',
        'instructions': [
            'Stand with arms at your sides',
            'Keep your arms straight (slight elbow bend only)',
            'Raise both arms out to the sides until shoulder height',
            'Pause briefly at the top',
            'Lower back down with control'
        ],
        'avoid': [
            'Bending your elbows too much',
            'Shrugging your shoulders up',
            'Raising arms above shoulder level',
            'Swinging or using momentum'
        ],
        'tracking_info': 'We track both shoulder angles, elbow straightness, shoulder shrugging, and arm symmetry.',
        'target_angle': 'Shoulder angle: ~80-90° at the top (shoulder height)',
        'demo_video': 'XPPfnSEATJA'
    }
}


# ==========================================
# ROUTES
# ==========================================

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        gender = request.form.get('gender')
        weight = request.form.get('weight_kg')
        height = request.form.get('height_cm')
        goal = request.form.get('fitness_goal')

        pw_hash = generate_password_hash(password)
        try:
            w_val = float(weight) if weight else None
            h_val = float(height) if height else None
        except ValueError:
            w_val, h_val = None, None

        user_id = db.create_user(username, pw_hash, gender, w_val, h_val, goal)
        if user_id:
            session['user_id'] = user_id
            return redirect(url_for('dashboard'))
        else:
            return render_template('register.html', error='Username already exists')

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = db.get_user_by_username(username)

        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            next_url = request.args.get('next')
            return redirect(next_url or url_for('dashboard'))
        else:
            return render_template('login.html', error='Invalid username or password')

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.pop('user_id', None)
    return redirect(url_for('login'))


@app.context_processor
def inject_user():
    user = None
    if 'user_id' in session:
        user = db.get_user_by_id(session['user_id'])
    return dict(current_user=user)


@app.route('/')
@login_required
def dashboard():
    stats = db.get_dashboard_stats(session['user_id'])
    recent = db.get_recent_workouts(session['user_id'], 5)
    achievements = db.get_achievements(session['user_id'])
    return render_template('dashboard.html',
                           stats=stats,
                           recent=recent,
                           achievements=achievements,
                           exercises=EXERCISES,
                           active_page='dashboard')


@app.route('/exercises')
@login_required
def exercises():
    return render_template('exercises.html', exercises=EXERCISES, active_page='exercises')


@app.route('/exercise/<exercise_id>')
@login_required
def exercise_demo(exercise_id):
    exercise = EXERCISES.get(exercise_id)
    if not exercise:
        return redirect(url_for('exercises'))
    return render_template('exercise_demo.html', exercise=exercise)


@app.route('/start/<exercise_id>')
@login_required
def start_exercise(exercise_id):
    """Launch the OpenCV camera session in a background thread and stream frames."""
    exercise = EXERCISES.get(exercise_id)
    if not exercise:
        return redirect(url_for('exercises'))

    current_user_id = session['user_id']
    ACTIVE_SESSIONS[current_user_id] = {'frame': None, 'status': 'active'}

    # Launch the camera session via background thread
    def run_session():
        import time as _time
        from logic import (Squat, BicepCurl, JumpingJacks, ShoulderPress,
                           Lunge, PushUp, HighKnees, LateralRaise)
        from vision_engine import VisionEngine
        from feedback import speak
        import cv2

        class_map = {
            'Squat': Squat, 'BicepCurl': BicepCurl, 'JumpingJacks': JumpingJacks,
            'ShoulderPress': ShoulderPress, 'Lunge': Lunge, 'PushUp': PushUp,
            'HighKnees': HighKnees, 'LateralRaise': LateralRaise
        }

        trainer_class = class_map.get(exercise['class_name'])
        if not trainer_class:
            return

        trainer = trainer_class()
        vision = VisionEngine()

        speak(f"Starting {trainer.name} session")

        # Use default camera (0)
        cap = cv2.VideoCapture(0)
        
        mode = "countdown"
        countdown_start = _time.time()
        session_start = 0  # Will be set when active starts
        last_spoken_sec = 6
        form_warnings = 0
        coach_tip = "Get into position..."

        while cap.isOpened() and ACTIVE_SESSIONS.get(current_user_id, {}).get('status') == 'active':
            ret, frame = cap.read()
            if not ret:
                break

            image, landmarks = vision.process_frame(frame)

            feedback_text = ""
            angle = 0
            
            current_t = _time.time()
            if mode == "countdown":
                remaining = 5 - (current_t - countdown_start)
                
                live_data = {
                    'mode': 'countdown',
                    'reps': 0, 'stage': 'N/A', 'angle': 0, 'warnings': 0,
                    'coach_tip': "Get into position..."
                }
                
                if remaining <= 0:
                    mode = "active"
                    session_start = _time.time()
                    speak("Begin!")
                    coach_tip = "Begin!"
                else:
                    import math
                    sec = int(math.ceil(remaining))
                    if sec != last_spoken_sec:
                        speak(str(sec))
                        last_spoken_sec = sec
                    
                    cv2.putText(image, f"Starting in {sec}...", (120, 240),
                                cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 255), 4, cv2.LINE_AA)
                    
                    live_data['countdown_val'] = sec
                    ACTIVE_SESSIONS[current_user_id]['data'] = live_data
                    
            elif mode == "active":
                if landmarks:
                    rep_complete, feedback_text, angle = trainer.process(landmarks)
                
                if feedback_text:
                    text_color = (0, 255, 0)
                    if any(kw in feedback_text.lower() for kw in ['menu', 'straighten', 'swing', 'lean', 'sag', 'pike',
                                                                    'bend', 'shrug', 'cave', 'uneven', 'half', 'shallow',
                                                                    'knee', 'higher', 'alternate']):
                        text_color = (0, 0, 255)
                        form_warnings += 1
                        coach_tip = feedback_text
                    else:
                        coach_tip = feedback_text
                    
                    cv2.putText(image, feedback_text, (10, 460),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, text_color, 2, cv2.LINE_AA)
                    speak(feedback_text)
                
                stage_text = getattr(trainer, 'stage', 'N/A')
                
                ACTIVE_SESSIONS[current_user_id]['data'] = {
                    'mode': 'active',
                    'reps': trainer.reps,
                    'stage': stage_text,
                    'angle': int(angle),
                    'warnings': form_warnings,
                    'coach_tip': coach_tip
                }

                cv2.rectangle(image, (0, 0), (350, 120), (245, 117, 16), -1)
                cv2.putText(image, trainer.name.upper(), (15, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 1, cv2.LINE_AA)
                cv2.putText(image, str(trainer.reps), (20, 100),
                            cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 255, 255), 2, cv2.LINE_AA)
                cv2.putText(image, "REPS", (20, 115),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)
                cv2.putText(image, stage_text, (150, 100),
                            cv2.FONT_HERSHEY_SIMPLEX, 1.5, (255, 255, 255), 2, cv2.LINE_AA)
                cv2.putText(image, f"Angle: {int(angle)}", (15, 145),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
                
                game_over_trigger = getattr(trainer, 'game_over', False)
                if game_over_trigger:
                    cv2.putText(image, "SESSION OVER", (130, 250),
                                cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 0, 255), 5, cv2.LINE_AA)

            ret_enc, buffer = cv2.imencode('.jpg', image)
            if ret_enc and current_user_id in ACTIVE_SESSIONS:
                ACTIVE_SESSIONS[current_user_id]['frame'] = buffer.tobytes()

            if mode == "active" and getattr(trainer, 'game_over', False):
                _time.sleep(3)
                break

        cap.release()

        # Save workout to database
        duration = _time.time() - session_start
        avg_speed = duration / max(trainer.reps, 1) if trainer.reps > 0 else 0
        fatigue = 2 if getattr(trainer, 'game_over', False) else 0
        if trainer.reps > 0:
            db.save_workout(
                user_id=current_user_id,
                exercise=trainer.name,
                reps=trainer.reps,
                duration=round(duration, 1),
                avg_rep_speed=round(avg_speed, 2),
                fatigue_level=fatigue,
                form_warnings=form_warnings
            )
            
        # Signal front-end to redirect
        if current_user_id in ACTIVE_SESSIONS:
            ACTIVE_SESSIONS[current_user_id]['status'] = 'completed'

    # Run in a thread so Flask stays responsive
    t = threading.Thread(target=run_session, daemon=True)
    t.start()

    return render_template('session_live.html', exercise=exercise)

# ==========================================
# STREAMING MJPEG & STATUS API
# ==========================================
def generate_frames(user_id):
    import time
    try:
        while True:
            session_data = ACTIVE_SESSIONS.get(user_id)
            if not session_data or session_data.get('status') == 'completed':
                break
            
            frame = session_data.get('frame')
            if frame:
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
            else:
                time.sleep(0.1)
            time.sleep(0.01)
    finally:
        # If the browser disconnects or the generator closes, forcefully stop the camera thread
        if user_id in ACTIVE_SESSIONS and ACTIVE_SESSIONS[user_id].get('status') == 'active':
            ACTIVE_SESSIONS[user_id]['status'] = 'stopped'

@app.route('/video_feed/<exercise_id>')
@login_required
def video_feed(exercise_id):
    return Response(generate_frames(session['user_id']), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/api/session_status')
@login_required
def session_status():
    session_data = ACTIVE_SESSIONS.get(session['user_id'], {})
    return jsonify({
        'status': session_data.get('status', 'unknown'),
        'data': session_data.get('data', {})
    })

@app.route('/api/end_session', methods=['POST'])
@login_required
def end_session_api():
    """Forces the background AI thread to stop tracking and releases the camera."""
    user_id = session['user_id']
    if user_id in ACTIVE_SESSIONS and ACTIVE_SESSIONS[user_id].get('status') == 'active':
        ACTIVE_SESSIONS[user_id]['status'] = 'stopped'
    return jsonify({'success': True, 'message': 'Session stopped.'})




@app.route('/history')
@login_required
def history():
    workouts = db.get_all_workouts(session['user_id'])
    return render_template('history.html', workouts=workouts, active_page='history')


@app.route('/analytics')
@login_required
def analytics():
    data = db.get_analytics_data(session['user_id'])
    stats = db.get_dashboard_stats(session['user_id'])
    return render_template('analytics.html', data=data, stats=stats, active_page='analytics')


# ==========================================
# API ENDPOINTS (for AJAX)
# ==========================================

@app.route('/api/stats')
@login_required
def api_stats():
    return jsonify(db.get_dashboard_stats(session['user_id']))


@app.route('/api/recent')
@login_required
def api_recent():
    return jsonify(db.get_recent_workouts(session['user_id'], 5))


@app.route('/api/analytics')
@login_required
def api_analytics():
    return jsonify(db.get_analytics_data(session['user_id']))


@app.route('/api/achievements')
@login_required
def api_achievements():
    return jsonify(db.get_achievements(session['user_id']))


@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    user_id = session['user_id']
    if request.method == 'POST':
        weight = request.form.get('weight_kg')
        height = request.form.get('height_cm')
        goal = request.form.get('fitness_goal')
        
        try:
            w_val = float(weight) if weight else None
            h_val = float(height) if height else None
        except ValueError:
            w_val, h_val = None, None
            
        db.update_user_profile(user_id, w_val, h_val, goal)
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('profile'))
        
    user = db.get_user_by_id(user_id)
    return render_template('profile.html', user=user, active_page='profile')


@app.route('/coach')
@login_required
def coach():
    user_id = session['user_id']
    chat_history = db.get_chat_history(user_id)
    return render_template('coach.html', active_page='coach', chat_history=chat_history)


@app.route('/api/chat', methods=['POST'])
@login_required
def api_chat():
    user_id = session['user_id']
    user = db.get_user_by_id(user_id)
    workouts = db.get_recent_workouts(user_id, 5)
    
    data = request.json
    user_message = data.get('message', '')
    
    if not user_message:
        return jsonify({'error': 'Message is required'}), 400
        
    db.save_chat_message(user_id, 'user', user_message)
        
    api_key = os.environ.get('GROQ_API_KEY')
    if not api_key:
        return jsonify({'error': 'GROQ_API_KEY environment variable not set. Please set it in your system.'}), 500
        
    try:
        client = Groq(api_key=api_key)
        
        # Format workouts for context
        if workouts:
            recent_workouts = ", ".join([f"{w['exercise']} ({w['reps']} reps)" for w in workouts])
        else:
            recent_workouts = "No workouts recorded yet."
            
        system_prompt = f'You are WatchWise Fit, an expert AI Personal Trainer. Your client is a {user["gender"]} ({user["weight_kg"]}kg, {user["height_cm"]}cm). Their exact fitness goal is "{user["fitness_goal"]}". RULE 1: Never paraphrase their goal (e.g., if they say "Muscle Building", do not call it "Bulking"). RULE 2: You only have access to track 8 exercises in this app: Squats, Bicep Curls, Jumping Jacks, Shoulder Press, Lunges, Push-Ups, High Knees, and Lateral Raises. Suggest ONLY these exercises for their routines. RULE 3: Here is their recent workout data and analytics: {recent_workouts}. Use this data to praise them or point out where they are struggling.'
        
        # Memory buildup
        messages = [{"role": "system", "content": system_prompt}]
        chat_history = db.get_chat_history(user_id)
        
        for row in chat_history:
            messages.append({"role": row['role'], "content": row['content']})
        
        completion = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=messages,
            temperature=0.7,
            max_tokens=600
        )
        response_text = completion.choices[0].message.content
        
        # Save assistant response
        db.save_chat_message(user_id, 'assistant', response_text)
        
        return jsonify({'response': response_text})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ==========================================
# RUN
# ==========================================
if __name__ == '__main__':
    print("\n" + "=" * 50)
    print("  AI PERSONAL TRAINER - Web Dashboard")
    print("  Open http://localhost:5000 in your browser")
    print("=" * 50 + "\n")
    app.run(debug=True, port=5000)
