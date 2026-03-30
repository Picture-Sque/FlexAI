import os

FILE_PATH = "web_app.py"

with open(FILE_PATH, "r", encoding="utf-8") as f:
    text = f.read()

# 1. Add ACTIVE_SESSIONS global
if "ACTIVE_SESSIONS = {}" not in text:
    text = text.replace(
        "# EXERCISE DATA (metadata for UI)",
        "# GLOBAL STATE\n# ==========================================\nACTIVE_SESSIONS = {}\n\n# ==========================================\n# EXERCISE DATA (metadata for UI)"
    )

    # Make Response available for generator
    text = text.replace("from flask import Flask, render_template, request, redirect, url_for, jsonify, session, flash", "from flask import Flask, render_template, request, redirect, url_for, jsonify, session, flash, Response")

# 2. Replace the start_exercise method
START_MARKER = "@app.route('/start/<exercise_id>')"
END_MARKER = "    return render_template('session_result.html', exercise=exercise)"

start_idx = text.find(START_MARKER)
end_idx = text.find(END_MARKER)

if start_idx != -1 and end_idx != -1:
    end_idx += len(END_MARKER)
    
    new_route = """@app.route('/start/<exercise_id>')
@login_required
def start_exercise(exercise_id):
    \"\"\"Launch the OpenCV camera session in a background thread and stream frames.\"\"\"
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

        # CHANGED: Use Laptop Camera (1) instead of Mobile (0)
        cap = cv2.VideoCapture(1, cv2.CAP_DSHOW)
        session_start = _time.time()
        form_warnings = 0

        while cap.isOpened() and ACTIVE_SESSIONS.get(current_user_id, {}).get('status') == 'active':
            ret, frame = cap.read()
            if not ret:
                break

            image, landmarks = vision.process_frame(frame)

            feedback_text = ""
            angle = 0
            
            if landmarks:
                rep_complete, feedback_text, angle = trainer.process(landmarks)

            # UI Drawing
            cv2.rectangle(image, (0, 0), (350, 120), (245, 117, 16), -1)
            cv2.putText(image, trainer.name.upper(), (15, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 1, cv2.LINE_AA)
            cv2.putText(image, str(trainer.reps), (20, 100),
                        cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 255, 255), 2, cv2.LINE_AA)
            cv2.putText(image, "REPS", (20, 115),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)
            
            stage_text = getattr(trainer, 'stage', 'N/A')
            cv2.putText(image, stage_text, (150, 100),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.5, (255, 255, 255), 2, cv2.LINE_AA)
            cv2.putText(image, f"Angle: {int(angle)}", (15, 145),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)

            if feedback_text:
                cv2.rectangle(image, (0, 420), (640, 480), (0, 0, 0), -1)
                text_color = (0, 255, 0)
                if any(kw in feedback_text.lower() for kw in ['menu', 'straighten', 'swing', 'lean', 'sag', 'pike',
                                                                'bend', 'shrug', 'cave', 'uneven', 'half', 'shallow',
                                                                'knee', 'higher', 'alternate']):
                    text_color = (0, 0, 255)
                    form_warnings += 1

                cv2.putText(image, feedback_text, (10, 460),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, text_color, 2, cv2.LINE_AA)
                speak(feedback_text)
                
            game_over_trigger = getattr(trainer, 'game_over', False)
            if game_over_trigger:
                cv2.putText(image, "SESSION OVER", (130, 250),
                            cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 0, 255), 5, cv2.LINE_AA)

            # --- VIDEO STREAM OVERRIDE ---
            # Instead of imshow, write JPG buffer to global dict
            ret_enc, buffer = cv2.imencode('.jpg', image)
            if ret_enc and current_user_id in ACTIVE_SESSIONS:
                ACTIVE_SESSIONS[current_user_id]['frame'] = buffer.tobytes()

            if game_over_trigger:
                _time.sleep(3) # Let the user see SESSION OVER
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
    while True:
        session_data = ACTIVE_SESSIONS.get(user_id)
        if not session_data or session_data.get('status') == 'completed':
            break
        
        frame = session_data.get('frame')
        if frame:
            yield (b'--frame\\r\\n'
                   b'Content-Type: image/jpeg\\r\\n\\r\\n' + frame + b'\\r\\n')
        else:
            time.sleep(0.1)
        time.sleep(0.01)

@app.route('/video_feed/<exercise_id>')
@login_required
def video_feed(exercise_id):
    return Response(generate_frames(session['user_id']), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/api/session_status')
@login_required
def session_status():
    session_data = ACTIVE_SESSIONS.get(session['user_id'], {})
    return jsonify({'status': session_data.get('status', 'unknown')})
"""

    text = text[:start_idx] + new_route + "\n" + text[end_idx:]

with open(FILE_PATH, "w", encoding="utf-8") as f:
    f.write(text)

print("web_app.py refactored successfully.")
