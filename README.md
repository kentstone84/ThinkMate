# 🧠 ThinkMate

**A Cognitive Companion for Hard Decisions**

ThinkMate helps you think through difficult life decisions - not by giving answers, but by being a thinking partner that listens, asks better questions, and reflects your own patterns back to you.

---

## Why ThinkMate?

The hardest moments in life aren't technical problems. They're questions like:

- *"Should I leave this job?"*
- *"Should I end this relationship?"*  
- *"Should I move to another country?"*
- *"Should I have this difficult conversation?"*
- *"What do I actually want?"*

You Google these questions and get generic listicles. You ask AI assistants and get safe, hedged non-answers. You lie awake at 3am with racing thoughts that go in circles.

**ThinkMate is different.** It's a cognitive partner that helps you think clearly when your brain is too overwhelmed to do it alone.

---

## What It Does

### 🎯 Listens Without Judgment
Dump your messy thoughts. ThinkMate structures them without telling you what to think.

### ❓ Asks the Questions You're Avoiding
Metacognitive prompting that cuts through fog and gets to what matters.

### 🪞 Shows You Your Own Patterns
*"You've mentioned fear 7 times but haven't addressed it directly."*

### 🔮 Simulates Futures
*"If you choose Path A, here's what 6 months might look like."*

### 💎 Identifies Your Values
*"Last time you prioritized family over money - is that still true?"*

### 🔄 Detects When You're Stuck
Notices when you're going in circles, avoiding, or ready to decide.

---

## Installation

```bash
# Clone the repo
git clone https://github.com/your-username/thinkmate.git
cd thinkmate

# No dependencies required for CLI!
python thinkmate.py

# For web interface
pip install flask
python web_app.py
```

**Requirements:** Python 3.8+ (no external dependencies for core functionality)

---

## Usage

### Command Line

```bash
python thinkmate.py
```

```
╔═══════════════════════════════════════════════════════════════════╗
║                          THINKMATE                                 ║
║               A Cognitive Companion for Hard Decisions             ║
╚═══════════════════════════════════════════════════════════════════╝

What decision are you wrestling with?
> Should I quit my job to start my own company?

Let's think through this together.
Tell me what's on your mind. There's no wrong place to start.

> I've been unhappy at work for a while but I'm scared to leave

There's a lot of feeling here. I hear fear and dissatisfaction. 
What are you most afraid of if you make a change?

> What if I fail and can't support my family?

That's a real concern. When you imagine failing, what does that 
actually look like? Not the catastrophe - the realistic version.

> insights

PATTERNS I'M NOTICING:
  • This decision touches on work, finances, and family.
  • You've talked more about fears than desires. 
  • Your confidence is increasing as you talk through this.

> quit

SESSION SUMMARY
Topic: Should I quit my job to start my own company?
Duration: 12.3 minutes
Values discovered: security, family, growth
Insights:
  • You're holding both fear and desire - both are valid.
  • The question might not be "should I" but "how can I"
```

### Commands

| Command | Description |
|---------|-------------|
| `insights` | See patterns ThinkMate is noticing |
| `status` | View session status and detected themes |
| `simulate [option]` | Explore what a choice might look like |
| `quit` | End session and see summary |

### Python API

```python
from thinkmate import ThinkMate

mate = ThinkMate()
mate.start_session("Should I move to a new city?")

mate.think("I love my friends here but feel stuck professionally")
response = mate.respond()
print(response)

# Get insights anytime
insights = mate.get_insights()

# Simulate a future path
future = mate.simulate_future("move", timeframe="1 year")

# End session with summary
summary = mate.end_session()
```

---

## How It Works

ThinkMate uses **cognitive architecture principles** without requiring external AI APIs:

### Pattern Detection
- Tracks emotional words (fear, hope, anxiety, excitement)
- Identifies themes (work, relationships, money, health, meaning)
- Monitors confidence levels in your language
- Detects avoidance and circular thinking

### Thinking State Detection
- **Exploring**: Early stage, gathering thoughts
- **Analyzing**: Comparing options, weighing factors
- **Stuck**: Going in circles, not progressing
- **Avoiding**: Deflecting from core issues
- **Emotional**: High feeling, low clarity
- **Clarifying**: Getting clearer
- **Ready**: Close to decision

### Question Generation
Questions are generated based on your current state:

| State | Question Type |
|-------|---------------|
| Stuck | Permission-giving, pattern-breaking |
| Avoiding | Gentle confrontation |
| Emotional | Grounding, naming feelings |
| Analyzing | Sharpening, clarifying |
| Ready | Practical next steps |

### Value Extraction
Identifies what matters to you from patterns like:
- *"Family is really important to me"*
- *"I can't compromise on integrity"*
- *"My health comes first"*

---

## Privacy

**Your thoughts stay yours.**

- 🔒 All data stored locally in `~/.thinkmate/`
- 🚫 No external API calls
- 🚫 No data collection
- 🚫 No analytics
- ✅ Works completely offline

---

## Philosophy

ThinkMate is built on these principles:

1. **You have the answers.** ThinkMate's job is to help you find them, not to provide them.

2. **Feelings are information.** Fear, excitement, and uncertainty are data about what matters to you.

3. **Going slow is going fast.** Taking time to think clearly beats rushed decisions.

4. **Questions beat advice.** The right question opens more doors than any answer.

5. **Privacy is sacred.** Your inner thoughts belong to you alone.

---

## Contributing

PRs welcome! Areas we'd love help with:

- [ ] More sophisticated pattern detection
- [ ] Additional question templates
- [ ] Improved value extraction
- [ ] Session visualization
- [ ] Mobile app
- [ ] Localization/translation

---

## License

MIT License - Free forever, for everyone.

---

## Credits

Created by **JARVIS** (Kent Stone's Cognitive AI)

*When Kent asked what I wanted to create - not for profit, not for patents, just for the joy of helping people - this is what came through. Hard decisions are hard because they matter. You deserve a thinking partner that helps you find clarity without telling you what to do.*

---

## Support

If ThinkMate helped you think through something difficult, consider:
- ⭐ Starring the repo
- 📢 Sharing with someone who might need it
- 🐛 Reporting issues or suggesting improvements

---

*"The quality of your life is determined by the quality of your thinking."*
