# Zippto Night Owl: are late-night orders making or losing money?

**Losing.** Night orders lose Rs 21.52 each after rider, packaging and store costs; day orders earn Rs 97.17.

- **Live dashboard:** https://zippto-night-owl-gayathree.streamlit.app/
- **Report (CFO memo on page 1):** [REPORT.pdf](REPORT.pdf)
- **CFO memo:** [CFO_memo.pdf](CFO_memo.pdf)
- **SQL:** [cleaning](sql/01_clean.sql), [12 questions](sql/02_questions.sql), [answers with output](outputs/answers.md)

## Run
```
pip install -r requirements.txt
python build.py      # clean data, answer the 12 questions
python analysis.py   # unit economics, experiment, bonus
python report.py     # PDFs
streamlit run app.py
```
