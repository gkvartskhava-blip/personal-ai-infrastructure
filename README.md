# Personal AI Infrastructure — ეტაპი 1

ეს არის საწყისი პროექტი და არა გაშვებული კვლევითი აგენტი. ორი აგენტის ადგილია: University Research Agent და ჯერ დაუკონფიგურირებელი Agent 02. არსებული Master Prompt და CONFIG.json გადატანილია; შენარჩუნებულია სამი ქვეყანა, 10 მიმართულება, 5 დღე და სხვა კვლევის წესები. არქიტექტურა განახლებულია GitHub Actions + Supabase + Cloudflare Workers + Telegram-ზე. არცერთი ფასიანი API, განრიგი ან ინტეგრაცია არ არის ჩართული.

## Windows / VS Code

1. ამოაარქივეთ ZIP და გახსენით `personal-ai-infrastructure` საქაღალდე VS Code-ში.
2. Terminal-ში გაუშვით `py main.py --smoke-test` (ან `python main.py --smoke-test`). Python-ის გარე ბიბლიოთეკები ჯერ არ არის საჭირო.
3. GitHub-ზე შექმენით ცარიელი **Private** repository სახელით `personal-ai-infrastructure` (README, .gitignore და license არ დაამატოთ).
4. გაუშვით:

```powershell
git init -b main
git add .
git commit -m "Initialize AI infrastructure"
git remote add origin https://github.com/YOUR_USERNAME/personal-ai-infrastructure.git
git push -u origin main
```

`YOUR_USERNAME` შეცვალეთ საკუთარი GitHub username-ით. თუ Git ითხოვს ავტორის მონაცემებს, დააყენეთ `git config user.name "YOUR_NAME"` და `git config user.email "YOUR_GITHUB_EMAIL"` (შესაძლებელია GitHub-ის noreply მისამართი) და გაიმეორეთ commit. ავტორიზაცია გაიარეთ Git-ის ბრაუზერის ფანჯარაში, თუ გამოჩნდა. არასოდეს ჩაწეროთ საიდუმლო გასაღები კოდში ან ჩატში.

5. GitHub → Actions → Infrastructure smoke test → Run workflow → main → Run workflow. თუ ღილაკი არ ჩანს, გადაამოწმეთ Actions-ის ჩართულობა და default branch.

წარმატების ნიშნული: `SMOKE TEST PASSED | No external APIs called | No AI charges`. GitHub-ის runner წუთები მაინც აღირიცხება.

## შემდეგი ეტაპები

Supabase, API, რეალური research runner, მეორე აგენტის განსაზღვრა, განრიგი, Telegram და Cloudflare ჯერ ასაწყობია. API ბიუჯეტი ჯერ არ არის დამტკიცებული. `main.py` მხოლოდ შემოწმებისთვისაა. `.env.example` შეიცავს მხოლოდ ცარიელ ველებს. საიდუმლოები მოგვიანებით განთავსდება GitHub Actions Secrets / Cloudflare secrets-ში.
