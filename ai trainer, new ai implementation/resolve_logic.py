import re

with open('logic.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Split by conflicts
# Pattern matches <<<<<<< ... ======= ... >>>>>>>
pattern = re.compile(r'<<<<<<< Updated upstream\n(.*?)\n=======\n(.*?)\n>>>>>>> Stashed changes\n', re.DOTALL)

def resolver(match):
    upstream = match.group(1)
    stash = match.group(2)
    
    # Heuristics to pick the right side
    if "BICEP CURL" in upstream or "BICEP CURL" in stash:
        return stash  # We want the dynamic arm detection
    
    if "elbow_angle < 40:" in upstream or "active_arm" in stash:
        return stash  # Bicep curl logic blocks
        
    if "half_rep" in upstream and "cheated_this_rep" in stash:
        return stash  # Bicep curl rep completion 
        
    if "SHOULDER PRESS" in upstream:
        # Upstream has Shoulder Press and Lunge Title. Stash has Lunge Title (Thigh split).
        # We want to keep Shoulder Press from Upstream, and use Stash's Lunge Title.
        # Upstream: ... \nclass ShoulderPress...\n...\n# CHILD CLASS 5: LUNGE 🦵\n...
        # Stash: # CHILD CLASS 4: LUNGE 🦵 (THIGH SPLIT ANTI-CHEAT)
        upstream_parts = upstream.split('# ==========================================\n# CHILD CLASS 5: LUNGE 🦵\n# ==========================================')
        if len(upstream_parts) == 2:
            return upstream_parts[0] + stash + '\n'
        return upstream + '\n'  # Fallback
        
    if "HighKnees" in upstream or "phrases_squatting" in stash:
        # Conflict in Lunge __init__ where upstream added HighKnees title? No, Lunge init.
        # Upstream has Lunge's phrases_lean, phrases_shallow. Stash has phrases_leaning, phrases_squatting.
        # We want Stash since it is the thigh split anti cheat lunge.
        return stash
        
    if "LATERAL RAISE" in upstream:
        return upstream # New exercise in upstream
        
    if "class Lunge" in upstream or "class Lunge" in stash:
         return stash

    # Default to stash for lunge process() logic, or if we can't tell, just use stash.
    if "torso_angle" in upstream and "symmetry" in stash:
        return stash
        
    # Catch all for the rest of Lunge logic
    return stash

new_content = pattern.sub(resolver, content)

with open('logic.py', 'w', encoding='utf-8') as f:
    f.write(new_content)

print("Conflicts resolved programmatically.")
