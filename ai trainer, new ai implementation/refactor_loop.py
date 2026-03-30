import os

with open('web_app.py', 'r', encoding='utf-8') as f:
    text = f.read()

START = "        # CHANGED: Use Laptop Camera (1) instead of Mobile (0)\n        cap = cv2.VideoCapture(1, cv2.CAP_DSHOW)"
END = "        cap.release()"

start_idx = text.find("        # CHANGED: Use Laptop Camera")
end_idx = text.find("        cap.release()")

if start_idx == -1 or end_idx == -1:
    print("Cannot find markers")
    import sys; sys.exit(1)

new_block = """        # CHANGED: Use Laptop Camera (1) instead of Mobile (0)
        cap = cv2.VideoCapture(1, cv2.CAP_DSHOW)
        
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

"""

final_text = text[:start_idx] + new_block + text[end_idx:]

with open('web_app.py', 'w', encoding='utf-8') as f:
    f.write(final_text)

print("SUCCESS")
