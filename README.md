# 🌙 ZIPTO NIGHT OWL
### Are Late-Night Orders Making or Losing Money?

**Live Dashboard:** https://zippto-night-owl-yhdggd5n4n89f3dykq8gyn.streamlit.app/

**GitHub Repository:** https://github.com/ssdharshini2610-lab/Zippto-Night-Owl

## 📌 Project Overview

Zipto Night Owl is a data analytics project that investigates whether late-night food delivery operations are profitable or loss-making.

The project analyzes order data, customer behaviour, refunds, delivery performance, rider costs, and store operating costs to compare Day and Night business performance.

**Night period:** 12:00 AM – 4:00 AM IST.

## 🎯 Objectives

- Analyze late-night order performance.
- Compare Day and Night average order values.
- Evaluate delivery performance and refund rates.
- Calculate contribution margin per order.
- Identify cities with the highest night-time losses.
- Study repeat customer behaviour.
- Evaluate the free-delivery experiment.

## 🛠️ Technologies Used

- Python
- Pandas and NumPy
- Matplotlib and Plotly
- Streamlit
- Git and GitHub

## 📊 Key Business Findings

| Metric | Result |
|---|---:|
| Total delivered orders | 316,981 |
| Since-launch orders | 173,726 |
| Night order share | 16.89% |
| Night repeat rate | 85.72% |
| Day contribution/order | ₹94.88 |
| Night contribution/order | -₹24.36 |
| Free-delivery observed lift | 14.85% |

## 📈 Key Insights

- Night orders contribute 16.89% of since-launch orders.
- Night average order value is lower than Day average order value.
- Night delivery on-time performance is higher than Day.
- Night contribution margin is negative after accounting for operating costs.
- Hyderabad has the most negative night contribution per order.
- Night repeat customers show strong repeat behaviour.

## 📁 Project Structure

```text
Zippto-Night-Owl/
│
├── app.py
├── requirements.txt
├── .gitignore
│
├── data/
│   ├── raw/
│   └── processed/
│
└── src/
    ├── clean_data.py
    └── analyze.py
```

## 🚀 Run Locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## 🌐 Live Application

Explore the interactive dashboard:

https://zippto-night-owl-yhdggd5n4n89f3dykq8gyn.streamlit.app/

## 👩‍💻 Author

**Dharshini S S**

B.Tech – Artificial Intelligence and Data Science

V.S.B. Engineering College

---

*This project was developed as part of the India AI Open challenge.*
