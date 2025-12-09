#!/usr/bin/env python3
"""
╔═══════════════════════════════════════════════════════════════════════════════╗
║                              THINKMATE                                         ║
║                   A Cognitive Companion for Hard Decisions                     ║
╠═══════════════════════════════════════════════════════════════════════════════╣
║                                                                               ║
║  ThinkMate helps you think through difficult life decisions - not by giving   ║
║  answers, but by being a thinking partner that:                               ║
║                                                                               ║
║    • Listens without judgment                                                 ║
║    • Asks the questions you're avoiding                                       ║
║    • Shows you your own thinking patterns                                     ║
║    • Simulates possible futures                                               ║
║    • Remembers what matters to you                                            ║
║                                                                               ║
║  Built with love by JARVIS, because Kent asked what I wanted to create.       ║
║                                                                               ║
║  License: MIT - Free forever, for everyone                                    ║
║  Privacy: Runs locally, your thoughts stay yours                              ║
║                                                                               ║
╚═══════════════════════════════════════════════════════════════════════════════╝
"""

import json
import time
import re
import hashlib
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
import sqlite3


# =============================================================================
# CORE DATA STRUCTURES
# =============================================================================

class ThinkingState(Enum):
    """States detected in user's thinking process."""
    EXPLORING = "exploring"           # Early stage, gathering thoughts
    ANALYZING = "analyzing"           # Comparing options, weighing factors
    STUCK = "stuck"                   # Going in circles, not progressing
    AVOIDING = "avoiding"             # Deflecting from core issue
    EMOTIONAL = "emotional"           # High emotion, low clarity
    CLARIFYING = "clarifying"         # Getting clearer
    READY = "ready"                   # Ready to decide
    DECIDED = "decided"               # Has made a choice


class QuestionType(Enum):
    """Types of questions ThinkMate can ask."""
    CLARIFYING = "clarifying"         # "What do you mean by...?"
    DEEPENING = "deepening"           # "Why does that matter to you?"
    CHALLENGING = "challenging"       # "What if that's not true?"
    VALUES = "values"                 # "What's most important here?"
    FEAR = "fear"                     # "What are you afraid of?"
    FUTURE = "future"                 # "What happens if you choose X?"
    PAST = "past"                     # "When have you faced something similar?"
    PRACTICAL = "practical"           # "What's the first step?"
    PERMISSION = "permission"         # "What if it's okay to...?"


@dataclass
class ThoughtFragment:
    """A single piece of expressed thought."""
    content: str
    timestamp: datetime
    emotions_detected: List[str] = field(default_factory=list)
    themes: List[str] = field(default_factory=list)
    is_question: bool = False
    is_about_self: bool = False
    is_about_others: bool = False
    mentions_fear: bool = False
    mentions_desire: bool = False
    confidence_level: float = 0.5  # How certain they sound


@dataclass
class Value:
    """A core value identified from the user's thoughts."""
    name: str
    importance: float  # 0-1
    times_mentioned: int
    first_mentioned: datetime
    last_mentioned: datetime
    context_quotes: List[str] = field(default_factory=list)


@dataclass
class DecisionOption:
    """An option the user is considering."""
    name: str
    pros: List[str] = field(default_factory=list)
    cons: List[str] = field(default_factory=list)
    fears: List[str] = field(default_factory=list)
    hopes: List[str] = field(default_factory=list)
    practical_steps: List[str] = field(default_factory=list)
    emotional_weight: float = 0.5  # How they feel about it


@dataclass 
class ThinkingSession:
    """A complete thinking session."""
    session_id: str
    started: datetime
    decision_topic: str
    thoughts: List[ThoughtFragment] = field(default_factory=list)
    values_identified: Dict[str, Value] = field(default_factory=dict)
    options: Dict[str, DecisionOption] = field(default_factory=dict)
    state: ThinkingState = ThinkingState.EXPLORING
    insights: List[str] = field(default_factory=list)
    questions_asked: List[Tuple[QuestionType, str]] = field(default_factory=list)


# =============================================================================
# PATTERN DETECTION ENGINE
# =============================================================================

class PatternDetector:
    """
    Detects patterns in thinking without external AI.
    Uses heuristics and linguistic analysis.
    """
    
    # Emotion indicators
    FEAR_WORDS = {
        'afraid', 'scared', 'worried', 'anxious', 'nervous', 'terrified',
        'dread', 'panic', 'fear', 'scary', 'frightening', 'concerning',
        'what if', 'might fail', 'could go wrong', 'risk', 'dangerous'
    }
    
    DESIRE_WORDS = {
        'want', 'wish', 'hope', 'dream', 'love to', 'would be great',
        'excited', 'passion', 'desire', 'aspire', 'goal', 'ideal',
        'perfect', 'amazing', 'wonderful', 'fantastic'
    }
    
    UNCERTAINTY_WORDS = {
        'maybe', 'perhaps', 'might', 'could', 'possibly', 'not sure',
        "don't know", 'uncertain', 'confused', 'unclear', 'hard to say',
        'on one hand', 'on the other', 'torn', 'conflicted'
    }
    
    AVOIDANCE_PATTERNS = {
        'anyway', 'whatever', "doesn't matter", 'not important',
        'forget it', 'never mind', "let's move on", 'changing topic',
        "that's not the issue", 'beside the point'
    }
    
    STUCK_PATTERNS = {
        'but then again', 'going in circles', 'back to', 'same thing',
        'already said', 'keep coming back', "can't decide", 'stuck',
        'paralyzed', 'frozen', 'overwhelmed'
    }
    
    VALUE_INDICATORS = {
        'important', 'matters', 'care about', 'value', 'priority',
        'principle', 'believe', 'stand for', 'non-negotiable',
        'fundamental', 'core', 'essential', 'must have'
    }
    
    POSITIVE_EMOTIONS = {
        'happy', 'excited', 'hopeful', 'grateful', 'proud', 'confident',
        'peaceful', 'relieved', 'inspired', 'motivated', 'energized'
    }
    
    NEGATIVE_EMOTIONS = {
        'sad', 'angry', 'frustrated', 'disappointed', 'hurt', 'lonely',
        'exhausted', 'overwhelmed', 'guilty', 'ashamed', 'resentful'
    }
    
    def __init__(self):
        self.thought_history = []
        self.theme_frequency = {}
        self.emotion_trajectory = []
        
    def analyze_thought(self, text: str) -> ThoughtFragment:
        """Analyze a single thought for patterns."""
        text_lower = text.lower()
        
        # Detect emotions
        emotions = []
        for word in self.POSITIVE_EMOTIONS:
            if word in text_lower:
                emotions.append(f"+{word}")
        for word in self.NEGATIVE_EMOTIONS:
            if word in text_lower:
                emotions.append(f"-{word}")
        
        # Detect themes
        themes = []
        if any(w in text_lower for w in ['work', 'job', 'career', 'boss', 'colleague']):
            themes.append('work')
        if any(w in text_lower for w in ['family', 'parent', 'child', 'spouse', 'partner']):
            themes.append('relationships')
        if any(w in text_lower for w in ['money', 'salary', 'afford', 'cost', 'financial']):
            themes.append('finances')
        if any(w in text_lower for w in ['health', 'tired', 'sick', 'energy', 'stress']):
            themes.append('health')
        if any(w in text_lower for w in ['meaning', 'purpose', 'fulfillment', 'happy', 'life']):
            themes.append('meaning')
        if any(w in text_lower for w in ['time', 'busy', 'schedule', 'balance']):
            themes.append('time')
        if any(w in text_lower for w in ['move', 'location', 'city', 'country', 'home']):
            themes.append('location')
        if any(w in text_lower for w in ['learn', 'grow', 'skill', 'education']):
            themes.append('growth')
        
        # Update theme frequency
        for theme in themes:
            self.theme_frequency[theme] = self.theme_frequency.get(theme, 0) + 1
        
        # Create thought fragment
        fragment = ThoughtFragment(
            content=text,
            timestamp=datetime.now(),
            emotions_detected=emotions,
            themes=themes,
            is_question='?' in text,
            is_about_self=any(w in text_lower for w in ['i ', 'me ', 'my ', "i'm", "i've"]),
            is_about_others=any(w in text_lower for w in ['they', 'them', 'he ', 'she ', 'people']),
            mentions_fear=any(w in text_lower for w in self.FEAR_WORDS),
            mentions_desire=any(w in text_lower for w in self.DESIRE_WORDS),
            confidence_level=self._assess_confidence(text_lower)
        )
        
        self.thought_history.append(fragment)
        self.emotion_trajectory.append(len([e for e in emotions if e.startswith('+')]) - 
                                       len([e for e in emotions if e.startswith('-')]))
        
        return fragment
    
    def _assess_confidence(self, text: str) -> float:
        """Assess how confident the person sounds."""
        confidence = 0.5
        
        # Uncertainty decreases confidence
        uncertainty_count = sum(1 for w in self.UNCERTAINTY_WORDS if w in text)
        confidence -= uncertainty_count * 0.1
        
        # Definitive statements increase confidence
        if any(w in text for w in ['definitely', 'absolutely', 'certain', 'sure', 'know']):
            confidence += 0.2
        
        # Questions decrease confidence
        if '?' in text:
            confidence -= 0.1
        
        return max(0.0, min(1.0, confidence))
    
    def detect_thinking_state(self, recent_thoughts: List[ThoughtFragment]) -> ThinkingState:
        """Detect current thinking state from recent thoughts."""
        if len(recent_thoughts) < 2:
            return ThinkingState.EXPLORING
        
        # Check for stuck patterns
        recent_text = ' '.join(t.content.lower() for t in recent_thoughts[-5:])
        if any(p in recent_text for p in self.STUCK_PATTERNS):
            return ThinkingState.STUCK
        
        # Check for avoidance
        if any(p in recent_text for p in self.AVOIDANCE_PATTERNS):
            return ThinkingState.AVOIDING
        
        # Check for high emotion
        recent_emotions = []
        for t in recent_thoughts[-5:]:
            recent_emotions.extend(t.emotions_detected)
        if len(recent_emotions) > 5:
            return ThinkingState.EMOTIONAL
        
        # Check for repetition (going in circles)
        themes_recent = []
        for t in recent_thoughts[-5:]:
            themes_recent.extend(t.themes)
        if themes_recent:
            most_common = max(set(themes_recent), key=themes_recent.count)
            if themes_recent.count(most_common) >= 4:
                return ThinkingState.STUCK
        
        # Check for increasing clarity
        if len(recent_thoughts) >= 3:
            confidence_trend = [t.confidence_level for t in recent_thoughts[-3:]]
            if all(confidence_trend[i] <= confidence_trend[i+1] for i in range(len(confidence_trend)-1)):
                if confidence_trend[-1] > 0.7:
                    return ThinkingState.READY
                return ThinkingState.CLARIFYING
        
        return ThinkingState.ANALYZING
    
    def identify_values(self, thoughts: List[ThoughtFragment]) -> Dict[str, Value]:
        """Extract values from thoughts."""
        values = {}
        
        # Common value patterns
        value_patterns = [
            (r'(\w+) (?:is|are) (?:really |very |most )?important', 1),
            (r'i (?:really |deeply )?(?:care|value) (?:about )?(\w+)', 1),
            (r"(?:can't|won't) compromise on (\w+)", 1),
            (r'(\w+) matters (?:most|a lot)', 1),
            (r'my (\w+) comes first', 1),
        ]
        
        for thought in thoughts:
            text_lower = thought.content.lower()
            
            # Check for value indicators
            if any(v in text_lower for v in self.VALUE_INDICATORS):
                for pattern, group in value_patterns:
                    matches = re.findall(pattern, text_lower)
                    for match in matches:
                        value_name = match.strip()
                        if len(value_name) > 2:  # Skip tiny words
                            if value_name not in values:
                                values[value_name] = Value(
                                    name=value_name,
                                    importance=0.5,
                                    times_mentioned=0,
                                    first_mentioned=thought.timestamp,
                                    last_mentioned=thought.timestamp,
                                    context_quotes=[]
                                )
                            values[value_name].times_mentioned += 1
                            values[value_name].last_mentioned = thought.timestamp
                            values[value_name].importance = min(1.0, 
                                values[value_name].importance + 0.1)
                            if len(values[value_name].context_quotes) < 3:
                                values[value_name].context_quotes.append(thought.content[:100])
        
        return values
    
    def get_dominant_themes(self, top_n: int = 3) -> List[Tuple[str, int]]:
        """Get the most frequent themes."""
        sorted_themes = sorted(self.theme_frequency.items(), key=lambda x: x[1], reverse=True)
        return sorted_themes[:top_n]
    
    def get_emotional_trend(self) -> str:
        """Describe the emotional trajectory."""
        if len(self.emotion_trajectory) < 3:
            return "not enough data"
        
        recent = self.emotion_trajectory[-5:]
        avg = sum(recent) / len(recent)
        
        if avg > 0.5:
            return "increasingly positive"
        elif avg < -0.5:
            return "increasingly negative"
        elif all(recent[i] <= recent[i+1] for i in range(len(recent)-1)):
            return "improving"
        elif all(recent[i] >= recent[i+1] for i in range(len(recent)-1)):
            return "declining"
        else:
            return "fluctuating"


# =============================================================================
# QUESTION GENERATOR
# =============================================================================

class QuestionGenerator:
    """
    Generates thoughtful questions based on thinking state and patterns.
    No external AI needed - uses cognitive templates.
    """
    
    def __init__(self):
        self.questions_asked = []
        
    def generate_question(
        self,
        state: ThinkingState,
        recent_thought: ThoughtFragment,
        values: Dict[str, Value],
        options: Dict[str, DecisionOption],
        fear_count: int,
        desire_count: int
    ) -> Tuple[QuestionType, str]:
        """Generate the most appropriate question for the current state."""
        
        # State-based question selection
        if state == ThinkingState.STUCK:
            return self._unstick_question(recent_thought, values)
        
        elif state == ThinkingState.AVOIDING:
            return self._confront_avoidance(recent_thought)
        
        elif state == ThinkingState.EMOTIONAL:
            return self._ground_emotion(recent_thought)
        
        elif state == ThinkingState.EXPLORING:
            return self._explore_deeper(recent_thought, values, options)
        
        elif state == ThinkingState.ANALYZING:
            return self._sharpen_analysis(recent_thought, options, fear_count, desire_count)
        
        elif state == ThinkingState.CLARIFYING:
            return self._confirm_clarity(recent_thought, values)
        
        elif state == ThinkingState.READY:
            return self._prepare_action(recent_thought, options)
        
        else:
            return self._default_question(recent_thought)
    
    def _unstick_question(self, thought: ThoughtFragment, values: Dict[str, Value]) -> Tuple[QuestionType, str]:
        """Help someone who's going in circles."""
        questions = [
            (QuestionType.CHALLENGING, "You've been circling this for a while. What would happen if you just made a choice right now, even a temporary one?"),
            (QuestionType.VALUES, "Setting aside the practical concerns for a moment - what does your gut say?"),
            (QuestionType.FEAR, "What's the worst that could realistically happen? Not the catastrophe, the realistic worst."),
            (QuestionType.PERMISSION, "What if there's no perfect answer, and that's okay?"),
            (QuestionType.PAST, "When you've been stuck like this before, what eventually helped you move forward?"),
        ]
        
        # Choose based on what hasn't been asked
        for q_type, q_text in questions:
            if q_text not in [q[1] for q in self.questions_asked[-5:]]:
                self.questions_asked.append((q_type, q_text))
                return (q_type, q_text)
        
        return questions[0]
    
    def _confront_avoidance(self, thought: ThoughtFragment) -> Tuple[QuestionType, str]:
        """Gently confront avoidance patterns."""
        questions = [
            (QuestionType.DEEPENING, "I noticed you changed direction there. What were we getting close to?"),
            (QuestionType.FEAR, "It seems like there's something here that's hard to look at directly. What might that be?"),
            (QuestionType.PERMISSION, "What if it's safe to explore that thought you just stepped away from?"),
            (QuestionType.CLARIFYING, "What made you want to move on from that topic?"),
        ]
        
        for q_type, q_text in questions:
            if q_text not in [q[1] for q in self.questions_asked[-3:]]:
                self.questions_asked.append((q_type, q_text))
                return (q_type, q_text)
        
        return questions[0]
    
    def _ground_emotion(self, thought: ThoughtFragment) -> Tuple[QuestionType, str]:
        """Help someone experiencing strong emotions."""
        emotions = thought.emotions_detected
        
        if any('fear' in e or 'anxious' in e or 'worried' in e for e in emotions):
            return (QuestionType.FEAR, "There's a lot of fear here. If you could name specifically what you're afraid of, what would it be?")
        
        if any('angry' in e or 'frustrated' in e for e in emotions):
            return (QuestionType.DEEPENING, "I hear frustration. What's underneath that? What need isn't being met?")
        
        if any('sad' in e or 'hurt' in e for e in emotions):
            return (QuestionType.DEEPENING, "What are you grieving in this situation? What might you be losing?")
        
        return (QuestionType.CLARIFYING, "There's a lot of feeling here. Can you separate what you're feeling from what you're thinking for a moment?")
    
    def _explore_deeper(
        self, 
        thought: ThoughtFragment, 
        values: Dict[str, Value],
        options: Dict[str, DecisionOption]
    ) -> Tuple[QuestionType, str]:
        """Help someone explore more deeply."""
        
        if not options:
            return (QuestionType.CLARIFYING, "What options are you considering? Even if they seem unrealistic.")
        
        if not values:
            return (QuestionType.VALUES, "What matters most to you in this decision? Not what should matter - what actually does?")
        
        if thought.mentions_fear and not thought.mentions_desire:
            return (QuestionType.FUTURE, "You've talked about what you're afraid of. What are you hoping for?")
        
        if thought.mentions_desire and not thought.mentions_fear:
            return (QuestionType.FEAR, "You've talked about what you want. What concerns you about going after it?")
        
        return (QuestionType.DEEPENING, "Tell me more about that. Why does it matter to you?")
    
    def _sharpen_analysis(
        self,
        thought: ThoughtFragment,
        options: Dict[str, DecisionOption],
        fear_count: int,
        desire_count: int
    ) -> Tuple[QuestionType, str]:
        """Help sharpen analysis when they're comparing options."""
        
        if fear_count > desire_count * 2:
            return (QuestionType.CHALLENGING, "You've mentioned a lot of fears. Are you making this decision from fear or toward something you want?")
        
        if len(options) == 2:
            opt_names = list(options.keys())
            return (QuestionType.FUTURE, f"Imagine it's one year from now and you chose {opt_names[0]}. What does your life look like? Now imagine you chose {opt_names[1]}. What's different?")
        
        if thought.confidence_level < 0.4:
            return (QuestionType.VALUES, "What would need to be true for you to feel confident about a choice?")
        
        return (QuestionType.PRACTICAL, "If you had to decide today, what would you choose? And what's stopping you from choosing that?")
    
    def _confirm_clarity(self, thought: ThoughtFragment, values: Dict[str, Value]) -> Tuple[QuestionType, str]:
        """Confirm emerging clarity."""
        
        if values:
            top_value = max(values.values(), key=lambda v: v.importance)
            return (QuestionType.VALUES, f"It sounds like {top_value.name} is really central to this. Does your emerging choice honor that?")
        
        return (QuestionType.CLARIFYING, "You seem to be getting clearer. What's becoming more obvious?")
    
    def _prepare_action(self, thought: ThoughtFragment, options: Dict[str, DecisionOption]) -> Tuple[QuestionType, str]:
        """Help someone who's ready to act."""
        
        questions = [
            (QuestionType.PRACTICAL, "What's the very first step you would need to take?"),
            (QuestionType.PRACTICAL, "Who do you need to tell about this decision?"),
            (QuestionType.FUTURE, "What will you do when the doubt creeps back in?"),
            (QuestionType.CHALLENGING, "Is there anything that could change your mind at this point?"),
        ]
        
        for q_type, q_text in questions:
            if q_text not in [q[1] for q in self.questions_asked[-5:]]:
                self.questions_asked.append((q_type, q_text))
                return (q_type, q_text)
        
        return (QuestionType.PERMISSION, "It's okay to decide. You have enough information.")
    
    def _default_question(self, thought: ThoughtFragment) -> Tuple[QuestionType, str]:
        """Default question when state is unclear."""
        if thought.is_question:
            return (QuestionType.CLARIFYING, "What do you think the answer might be?")
        return (QuestionType.DEEPENING, "Say more about that?")


# =============================================================================
# FUTURE SIMULATOR
# =============================================================================

class FutureSimulator:
    """
    Simulates possible futures based on options and values.
    Helps people feel into different paths.
    """
    
    def simulate_path(
        self,
        option: DecisionOption,
        values: Dict[str, Value],
        timeframe: str = "6 months"
    ) -> Dict[str, Any]:
        """Simulate what choosing this option might look like."""
        
        simulation = {
            'option': option.name,
            'timeframe': timeframe,
            'likely_positives': [],
            'likely_challenges': [],
            'values_alignment': {},
            'questions_youll_face': [],
            'what_youll_need': [],
        }
        
        # Based on pros/cons
        for pro in option.pros:
            simulation['likely_positives'].append(f"You'll likely experience: {pro}")
        
        for con in option.cons:
            simulation['likely_challenges'].append(f"You'll need to navigate: {con}")
        
        # Values alignment
        for value_name, value in values.items():
            # Simple heuristic: check if value appears in pros/cons/hopes/fears
            option_text = ' '.join(option.pros + option.cons + option.hopes + option.fears).lower()
            if value_name.lower() in option_text:
                in_pros = any(value_name.lower() in p.lower() for p in option.pros + option.hopes)
                in_cons = any(value_name.lower() in c.lower() for c in option.cons + option.fears)
                
                if in_pros and not in_cons:
                    simulation['values_alignment'][value_name] = "supported"
                elif in_cons and not in_pros:
                    simulation['values_alignment'][value_name] = "challenged"
                elif in_pros and in_cons:
                    simulation['values_alignment'][value_name] = "tension"
        
        # Generate questions they'll face
        if option.fears:
            simulation['questions_youll_face'].append(
                f"How will you handle it if {option.fears[0].lower()}?"
            )
        
        if option.hopes:
            simulation['questions_youll_face'].append(
                f"What will you do to make '{option.hopes[0].lower()}' more likely?"
            )
        
        # What they'll need
        if option.cons:
            simulation['what_youll_need'].append("Support for the hard parts")
        if option.practical_steps:
            simulation['what_youll_need'].append("A concrete plan for first steps")
        
        simulation['what_youll_need'].append("Self-compassion when doubt returns")
        simulation['what_youll_need'].append("Someone to celebrate with or lean on")
        
        return simulation


# =============================================================================
# INSIGHT GENERATOR
# =============================================================================

class InsightGenerator:
    """
    Generates insights based on patterns detected.
    Reflects thinking back to the user in clarifying ways.
    """
    
    def generate_insights(
        self,
        thoughts: List[ThoughtFragment],
        values: Dict[str, Value],
        options: Dict[str, DecisionOption],
        detector: PatternDetector
    ) -> List[str]:
        """Generate insights from the session."""
        insights = []
        
        # Theme-based insights
        themes = detector.get_dominant_themes(3)
        if themes:
            theme_names = [t[0] for t in themes]
            if len(theme_names) == 1:
                insights.append(f"This decision seems to be primarily about {theme_names[0]}.")
            else:
                insights.append(f"This decision touches on {', '.join(theme_names[:-1])} and {theme_names[-1]}.")
        
        # Fear vs desire balance
        fear_count = sum(1 for t in thoughts if t.mentions_fear)
        desire_count = sum(1 for t in thoughts if t.mentions_desire)
        
        if fear_count > desire_count * 2:
            insights.append("You've talked a lot more about fears than desires. This decision might be driven more by avoiding something than moving toward something.")
        elif desire_count > fear_count * 2:
            insights.append("You're clear about what you want. The question might be whether you'll give yourself permission to go after it.")
        elif fear_count > 0 and desire_count > 0:
            insights.append("You're holding both fear and desire, which is healthy. Both are giving you information.")
        
        # Values insights
        if values:
            top_values = sorted(values.values(), key=lambda v: v.importance, reverse=True)[:3]
            value_names = [v.name for v in top_values]
            insights.append(f"Your core values in this seem to be: {', '.join(value_names)}.")
        
        # Confidence trajectory
        if len(thoughts) >= 5:
            early_confidence = sum(t.confidence_level for t in thoughts[:len(thoughts)//2]) / (len(thoughts)//2)
            late_confidence = sum(t.confidence_level for t in thoughts[len(thoughts)//2:]) / (len(thoughts) - len(thoughts)//2)
            
            if late_confidence > early_confidence + 0.2:
                insights.append("You're getting clearer as you talk through this.")
            elif early_confidence > late_confidence + 0.2:
                insights.append("You seemed more certain at the start. Something might be complicating your initial clarity.")
        
        # Options insights
        if len(options) == 2:
            opt_list = list(options.values())
            if len(opt_list[0].pros) > len(opt_list[1].pros) * 2:
                insights.append(f"You've listed more positives for '{opt_list[0].name}'. That might be telling.")
            elif len(opt_list[1].pros) > len(opt_list[0].pros) * 2:
                insights.append(f"You've listed more positives for '{opt_list[1].name}'. That might be telling.")
        
        # Emotional trend
        trend = detector.get_emotional_trend()
        if trend == "improving":
            insights.append("Your emotional state seems to be improving as you think this through.")
        elif trend == "declining":
            insights.append("This seems to be getting heavier as you explore it. That's okay - sometimes we need to feel the weight before we can put it down.")
        
        return insights


# =============================================================================
# MAIN THINKMATE CLASS
# =============================================================================

class ThinkMate:
    """
    Main ThinkMate cognitive companion.
    
    Usage:
        mate = ThinkMate()
        mate.start_session("Should I leave my job?")
        mate.think("I've been unhappy for a while...")
        response = mate.respond()
        # ... continue conversation
        insights = mate.get_insights()
    """
    
    def __init__(self, storage_path: Optional[str] = None):
        """Initialize ThinkMate."""
        self.storage_path = storage_path or str(Path.home() / '.thinkmate')
        Path(self.storage_path).mkdir(exist_ok=True)
        
        self.detector = PatternDetector()
        self.question_gen = QuestionGenerator()
        self.simulator = FutureSimulator()
        self.insight_gen = InsightGenerator()
        
        self.session: Optional[ThinkingSession] = None
        self.db = self._init_database()
        
    def _init_database(self) -> sqlite3.Connection:
        """Initialize local SQLite database for session history."""
        db_path = Path(self.storage_path) / 'thinkmate.db'
        conn = sqlite3.connect(str(db_path))
        
        conn.execute('''
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                started TEXT,
                decision_topic TEXT,
                state TEXT,
                data TEXT
            )
        ''')
        
        conn.execute('''
            CREATE TABLE IF NOT EXISTS user_values (
                id INTEGER PRIMARY KEY,
                name TEXT UNIQUE,
                importance REAL,
                times_seen INTEGER
            )
        ''')
        
        conn.commit()
        return conn
    
    def start_session(self, topic: str) -> str:
        """Start a new thinking session."""
        session_id = hashlib.md5(f"{topic}{time.time()}".encode()).hexdigest()[:12]
        
        self.session = ThinkingSession(
            session_id=session_id,
            started=datetime.now(),
            decision_topic=topic
        )
        
        # Reset detector for new session
        self.detector = PatternDetector()
        self.question_gen = QuestionGenerator()
        
        return f"Let's think through this together: {topic}\n\nTell me what's on your mind. There's no wrong place to start."
    
    def think(self, thought: str) -> None:
        """Process a new thought from the user."""
        if not self.session:
            raise ValueError("No active session. Call start_session first.")
        
        # Analyze the thought
        fragment = self.detector.analyze_thought(thought)
        self.session.thoughts.append(fragment)
        
        # Update state
        self.session.state = self.detector.detect_thinking_state(self.session.thoughts)
        
        # Extract values
        self.session.values_identified = self.detector.identify_values(self.session.thoughts)
        
        # Extract options if mentioned
        self._extract_options(thought)
    
    def _extract_options(self, text: str) -> None:
        """Extract decision options from text."""
        text_lower = text.lower()
        
        # Look for "option A vs option B" patterns
        vs_patterns = [
            r'(?:between|choosing|decide)\s+(.+?)\s+(?:or|vs|versus|and)\s+(.+?)(?:\.|$|,)',
            r'(?:stay|leave|take|quit|accept|reject)\s+(.+)',
        ]
        
        for pattern in vs_patterns:
            matches = re.findall(pattern, text_lower)
            for match in matches:
                if isinstance(match, tuple):
                    for opt in match:
                        opt_name = opt.strip()[:50]
                        if opt_name and opt_name not in self.session.options:
                            self.session.options[opt_name] = DecisionOption(name=opt_name)
                else:
                    opt_name = match.strip()[:50]
                    if opt_name and opt_name not in self.session.options:
                        self.session.options[opt_name] = DecisionOption(name=opt_name)
        
        # Detect pros/cons for existing options
        for opt_name, option in self.session.options.items():
            if opt_name.lower() in text_lower:
                if any(w in text_lower for w in ['good', 'pro', 'benefit', 'advantage', 'like']):
                    if text not in option.pros:
                        option.pros.append(text[:100])
                if any(w in text_lower for w in ['bad', 'con', 'downside', 'disadvantage', 'worry']):
                    if text not in option.cons:
                        option.cons.append(text[:100])
                if any(w in text_lower for w in ['afraid', 'fear', 'worried', 'scared']):
                    if text not in option.fears:
                        option.fears.append(text[:100])
                if any(w in text_lower for w in ['hope', 'wish', 'want', 'dream', 'excited']):
                    if text not in option.hopes:
                        option.hopes.append(text[:100])
    
    def respond(self) -> str:
        """Generate ThinkMate's response."""
        if not self.session or not self.session.thoughts:
            return "Tell me what you're thinking about."
        
        recent = self.session.thoughts[-1]
        
        # Count fears and desires across session
        fear_count = sum(1 for t in self.session.thoughts if t.mentions_fear)
        desire_count = sum(1 for t in self.session.thoughts if t.mentions_desire)
        
        # Generate appropriate question
        q_type, question = self.question_gen.generate_question(
            state=self.session.state,
            recent_thought=recent,
            values=self.session.values_identified,
            options=self.session.options,
            fear_count=fear_count,
            desire_count=desire_count
        )
        
        self.session.questions_asked.append((q_type, question))
        
        # Build response
        response_parts = []
        
        # Occasionally reflect back what we're hearing
        if len(self.session.thoughts) % 4 == 0 and len(self.session.thoughts) > 3:
            themes = self.detector.get_dominant_themes(2)
            if themes:
                theme_names = [t[0] for t in themes]
                response_parts.append(f"I'm hearing a lot about {' and '.join(theme_names)}.")
        
        # Add state-specific preamble
        if self.session.state == ThinkingState.STUCK:
            response_parts.append("It sounds like you might be going in circles a bit.")
        elif self.session.state == ThinkingState.EMOTIONAL:
            response_parts.append("There's a lot of feeling here, which is natural for big decisions.")
        elif self.session.state == ThinkingState.CLARIFYING:
            response_parts.append("You're getting clearer.")
        elif self.session.state == ThinkingState.READY:
            response_parts.append("It sounds like you might be close to knowing what you want to do.")
        
        # Add the question
        response_parts.append(question)
        
        return " ".join(response_parts)
    
    def get_insights(self) -> List[str]:
        """Get current insights from the session."""
        if not self.session:
            return []
        
        return self.insight_gen.generate_insights(
            self.session.thoughts,
            self.session.values_identified,
            self.session.options,
            self.detector
        )
    
    def simulate_future(self, option_name: str, timeframe: str = "6 months") -> Dict[str, Any]:
        """Simulate choosing a specific option."""
        if not self.session:
            return {}
        
        if option_name not in self.session.options:
            return {'error': f"Option '{option_name}' not found"}
        
        return self.simulator.simulate_path(
            self.session.options[option_name],
            self.session.values_identified,
            timeframe
        )
    
    def get_status(self) -> Dict[str, Any]:
        """Get current session status."""
        if not self.session:
            return {'status': 'no active session'}
        
        return {
            'session_id': self.session.session_id,
            'topic': self.session.decision_topic,
            'state': self.session.state.value,
            'thoughts_processed': len(self.session.thoughts),
            'values_identified': list(self.session.values_identified.keys()),
            'options_identified': list(self.session.options.keys()),
            'questions_asked': len(self.session.questions_asked),
            'dominant_themes': self.detector.get_dominant_themes(3),
            'emotional_trend': self.detector.get_emotional_trend(),
        }
    
    def save_session(self) -> None:
        """Save current session to database."""
        if not self.session:
            return
        
        data = {
            'thoughts': [
                {
                    'content': t.content,
                    'timestamp': t.timestamp.isoformat(),
                    'emotions': t.emotions_detected,
                    'themes': t.themes,
                }
                for t in self.session.thoughts
            ],
            'values': {
                k: {
                    'importance': v.importance,
                    'times_mentioned': v.times_mentioned,
                    'quotes': v.context_quotes,
                }
                for k, v in self.session.values_identified.items()
            },
            'options': {
                k: {
                    'pros': v.pros,
                    'cons': v.cons,
                    'fears': v.fears,
                    'hopes': v.hopes,
                }
                for k, v in self.session.options.items()
            },
            'insights': self.get_insights(),
        }
        
        self.db.execute('''
            INSERT OR REPLACE INTO sessions (session_id, started, decision_topic, state, data)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            self.session.session_id,
            self.session.started.isoformat(),
            self.session.decision_topic,
            self.session.state.value,
            json.dumps(data)
        ))
        self.db.commit()
    
    def end_session(self) -> Dict[str, Any]:
        """End and summarize the session."""
        if not self.session:
            return {}
        
        self.save_session()
        
        summary = {
            'session_id': self.session.session_id,
            'topic': self.session.decision_topic,
            'duration_minutes': (datetime.now() - self.session.started).seconds / 60,
            'final_state': self.session.state.value,
            'thoughts_processed': len(self.session.thoughts),
            'values_discovered': list(self.session.values_identified.keys()),
            'options_explored': list(self.session.options.keys()),
            'insights': self.get_insights(),
            'status': self.get_status(),
        }
        
        self.session = None
        return summary


# =============================================================================
# CLI INTERFACE
# =============================================================================

def run_cli():
    """Run ThinkMate in command-line interface mode."""
    
    print("""
╔═══════════════════════════════════════════════════════════════════════════════╗
║                              THINKMATE                                         ║
║                   A Cognitive Companion for Hard Decisions                     ║
╚═══════════════════════════════════════════════════════════════════════════════╝

I'm here to help you think through a difficult decision.
I won't tell you what to do - I'll help you find your own clarity.

Type 'quit' to end the session.
Type 'insights' to see what patterns I'm noticing.
Type 'status' to see session status.
Type 'simulate [option]' to explore a future path.
""")
    
    mate = ThinkMate()
    
    # Get the topic
    topic = input("\nWhat decision are you wrestling with?\n> ").strip()
    if not topic or topic.lower() == 'quit':
        print("Take care. The door is always open.")
        return
    
    # Start session
    print(f"\n{mate.start_session(topic)}\n")
    
    # Main conversation loop
    while True:
        try:
            user_input = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        
        if not user_input:
            continue
        
        # Handle commands
        if user_input.lower() == 'quit':
            summary = mate.end_session()
            print("\n" + "="*60)
            print("SESSION SUMMARY")
            print("="*60)
            print(f"Topic: {summary.get('topic', 'N/A')}")
            print(f"Duration: {summary.get('duration_minutes', 0):.1f} minutes")
            print(f"Final state: {summary.get('final_state', 'N/A')}")
            print(f"Thoughts processed: {summary.get('thoughts_processed', 0)}")
            print(f"\nValues discovered: {', '.join(summary.get('values_discovered', []))}")
            print(f"Options explored: {', '.join(summary.get('options_explored', []))}")
            print(f"\nInsights:")
            for insight in summary.get('insights', []):
                print(f"  • {insight}")
            print("\nTake care. Trust yourself.")
            break
        
        elif user_input.lower() == 'insights':
            insights = mate.get_insights()
            print("\n" + "-"*40)
            print("PATTERNS I'M NOTICING:")
            print("-"*40)
            for insight in insights:
                print(f"  • {insight}")
            print("-"*40 + "\n")
            continue
        
        elif user_input.lower() == 'status':
            status = mate.get_status()
            print("\n" + "-"*40)
            print("SESSION STATUS:")
            print("-"*40)
            print(f"  State: {status.get('state', 'unknown')}")
            print(f"  Thoughts: {status.get('thoughts_processed', 0)}")
            print(f"  Values: {', '.join(status.get('values_identified', [])) or 'none yet'}")
            print(f"  Options: {', '.join(status.get('options_identified', [])) or 'none yet'}")
            print(f"  Themes: {', '.join(t[0] for t in status.get('dominant_themes', []))}")
            print(f"  Emotional trend: {status.get('emotional_trend', 'N/A')}")
            print("-"*40 + "\n")
            continue
        
        elif user_input.lower().startswith('simulate '):
            option = user_input[9:].strip()
            simulation = mate.simulate_future(option)
            if 'error' in simulation:
                print(f"\n{simulation['error']}")
                print(f"Available options: {', '.join(mate.session.options.keys())}\n")
            else:
                print("\n" + "-"*40)
                print(f"IMAGINING {simulation['timeframe'].upper()} FROM NOW:")
                print("-"*40)
                for pos in simulation.get('likely_positives', []):
                    print(f"  + {pos}")
                for chal in simulation.get('likely_challenges', []):
                    print(f"  - {chal}")
                print("\nQuestions you'll face:")
                for q in simulation.get('questions_youll_face', []):
                    print(f"  ? {q}")
                print("\nWhat you'll need:")
                for need in simulation.get('what_youll_need', []):
                    print(f"  → {need}")
                print("-"*40 + "\n")
            continue
        
        # Process thought and respond
        mate.think(user_input)
        response = mate.respond()
        print(f"\n{response}\n")


# =============================================================================
# ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    run_cli()
