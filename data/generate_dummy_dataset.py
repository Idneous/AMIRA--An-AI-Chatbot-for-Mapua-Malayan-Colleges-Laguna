"""
generate_dummy_dataset.py (v3.1 — High Volume Combinatorial)

Generates an expanded, high-diversity DUMMY dataset for AMIRA's intent classifier.
Fixed: Removed premature set-deduplication to preserve full combinatorial volume.
Target: ~1,600 to 2,400+ unique samples across 16 intent classes.
"""

import csv
import random

random.seed(42)

# Sample entities for slot filling
PROGRAMS = [
    "BS Computer Science", "BS CS", "BS Information Technology", "BS IT",
    "BS Computer Engineering", "BS CpE", "BS Civil Engineering", "BS Accountancy",
    "BS Psychology", "BS Nursing", "BS Aviation", "BS Business Administration",
    "BS Industrial Engineering", "Senior High School", "STEM strand", "HUMSS"
]

TIMEFRAMES = [
    "per sem", "per term", "for 1st year", "this incoming school year",
    "sa buong taon", "for 1st trimester", "this upcoming sem"
]

ABBREVIATIONS = {
    "magkano": ["hm", "magkno", "mgkano", "magkano po"],
    "requirements": ["reqs", "requirement", "requirements po", "mga kailangan"],
    "schedule": ["sched", "sked", "schedule po"],
    "kailan": ["kelan", "kailan po", "when"],
    "tuition": ["tuition fee", "tf", "tuition"],
    "entrance exam": ["exam", "entrance examination", "cet", "admission exam"],
}


def apply_noise(text: str) -> str:
    """Applies realistic chat-style noise: casing, missing punctuation, and abbreviation swaps."""
    r = random.random()
    if r < 0.30:
        text = text.lower()
    elif r < 0.45:
        text = text.strip("?.").lower()
    elif r < 0.50:
        text = text.upper()
        
    if random.random() < 0.15 and text.endswith("?"):
        text = text.replace("?", "???")
    return text


def build_tuition_inquiry():
    samples = []
    prefixes = [
        "Magkano po", "How much is", "Hm po", "Ask ko lang magkano",
        "May ideya po ba magkano", "Ano po ang total cost of", "Can you give me the breakdown for",
        "Magkano gagastusin sa", "Hm tuition for"
    ]
    items = [
        "tuition fee", "miscellaneous fee", "down payment", "total bill",
        "bayarin", "per term fee", "installment option", "matriculation fee"
    ]

    for p in PROGRAMS:
        for pre in prefixes:
            for item in random.sample(items, 3):
                samples.append(f"{pre} {item} sa {p}?")
                samples.append(f"{pre} {item} for {p} {random.choice(TIMEFRAMES)}?")
                
    extra_static = [
        "May discount ba sa tuition kung scholar?",
        "Pwede po ba hulugan ang tuition fee sa enrollment?",
        "Magkano ang downpayment bago makapag-enroll?",
        "How much is the tuition fee breakdown per trimester?",
        "Is credit card payment accepted for tuition fee payment?",
        "Ilang installment payments po pwede sa tuition?",
        "Ano pong kaibahan ng tuition fee sa miscellaneous fee?",
        "May penalty po ba kapag late nagbayad ng tuition?",
        "Magkano po ang per unit rate sa college?",
        "Magkano po ang estimadong tuition sa 1st year engineering?",
    ]
    return samples + extra_static


def build_admission_requirements():
    samples = []
    prefixes = ["Ano po ang mga", "What are the", "Kailangan po ba ng", "List of", "Anong mga", "Ano-ano ang mga"]
    docs = ["Form 137", "Good Moral Certificate", "PSA Birth Certificate", "2x2 picture", "report card", "transfer credentials", "medical certificate"]
    suffixes = ["for freshmen applicants", "para makapasok sa MMCL", "for incoming college students", "bago mag-apply", "for SHS graduates"]

    for doc in docs:
        for pre in prefixes:
            for suf in suffixes:
                samples.append(f"{pre} {doc} {suf}?")
                samples.append(f"Kailangan po ba isumite ang {doc} para sa admission?")

    for p in PROGRAMS:
        samples.append(f"What are the specific entry requirements for {p}?")
        samples.append(f"Ano pong requirements kailangan ihanda para sa {p}?")

    extra_static = [
        "Do you accept photocopies of requirements or original documents only?",
        "Paano po kung kulang o incomplete pa ang admission requirements ko?",
        "Mandatory po ba ang NSO or PSA birth cert upon submission?",
        "Ano po ang minimum GPA requirement to be admitted?",
        "What supporting documents do I need to prepare for enrollment eligibility?",
    ]
    return samples + extra_static


def build_application_process():
    samples = []
    actions = ["mag-apply online", "submit my application form", "start my application", "apply for admission", "mag-fill out ng form", "mag-process ng admission"]
    platforms = ["sa website", "through the portal", "walk-in sa campus", "online", "sa admissions office"]

    for act in actions:
        for plat in platforms:
            samples.append(f"Paano po {act} {plat}?")
            samples.append(f"What are the step-by-step instructions to {act}?")
            samples.append(f"Pwede po ba {act} {plat}?")

    for p in PROGRAMS:
        samples.append(f"Saan po ang link para mag-apply for {p}?")
        samples.append(f"What is the first step in applying for {p}?")

    extra_static = [
        "How do I track my online application status?",
        "Ano pong susunod na step pagkatapos mag-submit ng online application?",
        "Can I edit my application details after submitting?",
        "Is the application process fully online or do I need to visit the campus?",
        "Ilang araw po bago ma-process ang na-submit kong application form?",
        "Paano ko po malalaman kung pumasok ang application registration ko?",
    ]
    return samples + extra_static


def build_scholarship_inquiry():
    samples = []
    types = ["academic scholarship", "athletic/varsity scholarship", "ESC voucher", "sibling discount", "financial assistance", "alumni discount", "presidential scholarship"]
    questions = ["May inooffer po ba kayong", "Paano mag-apply ng", "What are the qualifications for", "Is there a", "Paano ma-validate ang", "Sino ang eligible sa"]

    for t in types:
        for q in questions:
            samples.append(f"{q} {t}?")
            samples.append(f"{q} {t} for incoming freshmen?")

    for p in PROGRAMS:
        samples.append(f"May scholarship options po ba na available specifically for {p}?")

    extra_static = [
        "Do scholarships cover 100% full tuition or partial discount only?",
        "Ano pong maintaining grade or GPA required para ma-renew ang scholarship?",
        "Tumatanggap po ba kayo ng DepEd Senior High School voucher?",
        "Deadline po kailan ng scholarship application for next sem?",
        "Paano po malalaman kung approved na ang scholarship application?",
    ]
    return samples + extra_static


def build_program_inquiry():
    samples = []
    inquiries = ["What is the curriculum for", "Anong mga subjects ang itatake sa", "Is there a board exam for", "Ilang taon ang", "What specializations are available in", "Ano ang course description ng"]

    for p in PROGRAMS:
        for inq in inquiries:
            samples.append(f"{inq} {p}?")
            samples.append(f"Meron po ba kayong {p} program sa MMCL?")

    extra_static = [
        "What degree programs and strands are offered at Mapua MCL?",
        "Ano po ang kaibahan ng BS Computer Science sa BS Information Technology?",
        "Do you offer evening or online blended learning classes for working students?",
        "Meron po ba kayong graduate programs or Master's degrees?",
        "Is the nursing program accredited with clinical hospital training?",
    ]
    return samples + extra_static


def build_enrollment_schedule():
    samples = []
    questions = ["Kailan po ang start ng", "When is the deadline for", "What is the schedule of", "Hanggang kailan ang", "Ano ang exact dates ng", "Kailan ang huling araw ng"]
    events = ["enrollment period", "classes for 1st trimester", "late enrollment", "application submission", "freshman registration", "subject reservation"]

    for q in questions:
        for ev in events:
            samples.append(f"{q} {ev}?")

    for p in PROGRAMS:
        samples.append(f"When does enrollment close for {p}?")
        samples.append(f"Kailan po ang start ng classes para sa {p}?")

    extra_static = [
        "What time does the admissions office open during enrollment week?",
        "Open pa po ba ang enrollment ngayon or closed na?",
        "Meron po bang extension ang deadline ng enrollment?",
        "What is the full academic calendar timeline for this coming school year?",
    ]
    return samples + extra_static


def build_entrance_exam():
    samples = []
    questions = ["When is the", "Magkano ang fee para sa", "What are the coverage topics for", "Ano ang dapat dalhin sa", "Saan ang venue ng", "May reviewer po ba para sa"]
    terms = ["entrance exam", "admission test", "entrance examination schedule", "exam room assignment", "mcl entrance exam"]

    for q in questions:
        for t in terms:
            samples.append(f"{q} {t}?")

    for p in PROGRAMS:
        samples.append(f"May separate entrance exam po ba specially for {p}?")

    extra_static = [
        "Are calculators allowed during the entrance examination?",
        "Pwede po bang mag-book ng Saturday exam schedule?",
        "How many days or weeks before entrance exam results are released?",
        "Is the entrance exam conducted online or face-to-face on campus?",
        "Can I reschedule my entrance exam permit before my scheduled date?",
        "What valid IDs do I need to present on exam day?",
    ]
    return samples + extra_static


def build_failed_exam():
    samples = []
    prefixes = [
        "Bumagsak po ako sa entrance exam",
        "I already failed the entrance test",
        "Did not pass the exam",
        "Hindi ako nakapasa sa entrance exam",
        "I received a failing grade on my exam",
        "Bagsak po ako sa admission test"
    ]
    suffixes = [
        "ano po pwedeng gawin?",
        "can I retake it this trimester?",
        "is there a conditional admission option?",
        "pwede pa rin po ba ako mag-enroll?",
        "what are my alternative options?",
        "can I shift or choose another program instead?",
        "may re-evaluation po ba?"
    ]

    for pre in prefixes:
        for suf in suffixes:
            samples.append(f"{pre}, {suf}")

    for p in PROGRAMS:
        samples.append(f"Bumagsak po ako sa exam for {p}, pwede po ba lumipat ng ibang course?")

    extra_static = [
        "Sayang bumagsak ako sa entrance exam, kailan po pwedeng mag-retake?",
        "I flunked the exam last week, can I re-apply next semester?",
        "May reconsidering process po ba kung konti lang ang kulang sa passing score?",
        "Failed the entrance test this morning, advise on next steps please.",
    ]
    return samples + extra_static


def build_transferee_inquiry():
    samples = []
    questions = ["Paano po ang process para sa", "What are the transferee requirements for", "Ilang units ang ma-crecredit sa", "Do you accept transferees for", "Anong requirements ng transferee sa"]

    for p in PROGRAMS:
        for q in questions:
            samples.append(f"{q} {p}?")

    extra_static = [
        "I am a transferee from another university, how do I apply?",
        "Paano po ang evaluation of credited subjects and course curriculum?",
        "Do transferees need to submit Honorable Dismissal and Transcript of Records?",
        "Tumatanggap po ba kayo ng transferees ngayong 2nd trimester?",
        "May entrance exam or interview po ba specifically for transferee applicants?",
        "Gaano katagal ang process ng credit evaluation of subjects?",
        "Credited po ba ang General Education subjects from previous school?",
    ]
    return samples + extra_static


def build_registrar_concern():
    docs = ["Transcript of Records (TOR)", "Certificate of Enrollment", "Diploma copy", "Good Moral Certificate", "Course Description / Syllabus", "CAV Red Ribbon authentication", "Honorable Dismissal"]
    prefixes = ["Paano po kumuha ng", "How can I request my", "Saan pwede mag-apply for", "What is the processing time for", "Magkano po fee for"]

    samples = []
    for doc in docs:
        for pre in prefixes:
            samples.append(f"{pre} {doc}?")

    extra_static = [
        "Where is the Registrar office located on campus?",
        "Can I request academic records online or is personal appearance required?",
        "How much does it cost to request an official sealed copy of TOR?",
        "Paano po malalaman kung ready for pickup na ang nirequest kong records?",
        "Who do I contact regarding corrections on my official student record name?",
    ]
    return samples + extra_static


def build_treasury_concern():
    samples = []
    queries = [
        "How to request an Official Receipt (OR)?",
        "Paano kumuha ng Statement of Account (SOA)?",
        "Saan po pupunta para sa billing inquiry and tuition clarification?",
        "How do I request a refund for overpayment or dropped subjects?",
        "Can I ask for an itemized breakdown of my billing statement?",
        "Paano po mag-pay ng remaining outstanding balance from previous term?",
        "Where do I present or submit my physical proof of payment deposit slip?",
        "Can Treasury confirm if my scholarship discount has been applied to my bill?",
        "What are the official Treasury office hours for onsite payment settlement?",
        "May clearance hold po ako galing sa Treasury, paano ma-clear?",
    ]
    for q in queries:
        samples.append(q)
        samples.append(f"Treasury concern: {q}")
        samples.append(f"Ask lang sa Treasury, {q.lower()}")
        samples.append(f"Good morning Treasury office, {q.lower()}")
    return samples


def build_student_services():
    samples = []
    services = [
        "What recognized student organizations, clubs, and councils can I join?",
        "Saan po matatagpuan ang Campus Clinic at Guidance Counseling Office?",
        "How do I apply for varsity team tryouts and athletic sports clubs?",
        "Where do I request a replacement for lost or damaged student ID card?",
        "Do you have mental health support services, peer mentoring, or guidance counselors?",
        "Ano pong student welfare and extracurricular activities are available for freshmen?",
        "Where can I report lost and found items on campus?",
        "Saan po pwedeng magpa-validate ng student ID badge?",
        "May locker rental services po ba for students sa campus?",
    ]
    for s in services:
        samples.append(s)
        samples.append(f"Student Services Inquiry: {s}")
        samples.append(f"Regarding student services, {s.lower()}")
    return samples


def build_general_inquiry():
    phrases = [
        "Hi good morning po", "Hello ask ko lang", "Magandang araw po", "Good afternoon, question lang",
        "Hi there, need help", "Excuse me, pwede magtanong?", "Info please", "Hello, interested applicant here",
        "May tao po ba dito na pwedeng mag-assist?", "Hi AMIRA, quick question lang", "Can someone help me with my inquiry?",
        "Good day MMCL admissions", "Hello po, ask lang", "Hi, is this the official chatbot?"
    ]
    samples = []
    for p in phrases:
        samples.append(p)
        samples.append(f"{p} :)")
        samples.append(f"{p}...")
        samples.append(f"{p}! May iask lang po ako")
    return samples


def build_payment_fee_concern():
    samples = []
    fees = ["400 pesos admission fee", "entrance exam fee", "reservation fee", "application processing fee", "medical fee"]
    channels = ["GCash", "Maya", "Bank Transfer", "Over-the-counter", "Credit Card", "Admissions Cashier", "7-Eleven"]

    for fee in fees:
        for ch in channels:
            samples.append(f"Pwede po ba magbayad ng {fee} via {ch}?")
            samples.append(f"How to pay the {fee} through {ch}?")
            samples.append(f"Nagtatanggap po ba kayo ng {ch} payment for {fee}?")

    extra_static = [
        "Where do I send or upload the screenshot proof of payment for my entrance test fee?",
        "Saan po pwedeng makuha ang reference payment control number?",
        "Is the 400 pesos entrance exam fee non-refundable?",
        "Na-deduct na po ang bayad sa GCash ko pero pending pa rin sa portal, kanino po magco-complain?",
    ]
    return samples + extra_static


def build_program_change():
    samples = []
    prefixes = [
        "Can I still change my course?", "Gusto ko po mag-shift ng program", "Is it possible to switch courses",
        "Enrolled na po ako pero gusto ko palitan program ko", "Paano mag-change course", "Gusto ko mag-change preference ng program"
    ]
    suffixes = [
        "even after paying the reservation fee?", "mid-enrollment process?", "bago mag-start ang classes?",
        "after submitting my enrollment form?", "from one engineering program to another?", "habang ongoing ang admission?"
    ]

    for pre in prefixes:
        for suf in suffixes:
            samples.append(f"{pre} {suf}")

    for p in PROGRAMS:
        samples.append(f"Naka-enroll na po ako sa {p}, pwede pa po ba lumipat sa ibang course?")

    extra_static = [
        "Ano po ang process and fee for mid-enrollment program change?",
        "Ma-tra-transfer po ba ang naibayad kong tuition kapag nagpalit ako ng course bago mag-start ang term?",
        "Na-lock na po ba ang course preference choice ko pagkatapos magbayad?",
    ]
    return samples + extra_static


def build_institutional_usp():
    samples = []
    topics = [
        "partnership with Arizona State University (ASU)",
        "high graduate employability rate",
        "competitive advantage over state universities and public colleges",
        "global international exposure and exchange student opportunities",
        "exclusivity and advantages of Mapua MCL education",
        "outcomes-based education system (OBE)"
    ]

    for t in topics:
        samples.append(f"What makes MMCL unique regarding its {t}?")
        samples.append(f"Tell me more about MMCL's {t}.")
        samples.append(f"Ano po ang edge ng Mapua MCL pagdating sa {t}?")

    for p in PROGRAMS:
        samples.append(f"Why should I choose MMCL's {p} program compared to other top universities?")

    extra_static = [
        "What sets Mapua MCL apart from competing universities in Laguna?",
        "Bakit mas magandang mag-aral sa Mapua MCL, ano ang unique features niyo?",
        "Is it true that MMCL curriculum is aligned with Arizona State University standards?",
        "What are the benefits of the ASU collaboration to incoming college students?",
    ]
    return samples + extra_static


# Generator Mapping
GENERATORS = {
    "Tuition Inquiry": build_tuition_inquiry,
    "Admission Requirements": build_admission_requirements,
    "Application Process": build_application_process,
    "Scholarship Inquiry": build_scholarship_inquiry,
    "Program Inquiry": build_program_inquiry,
    "Enrollment Schedule": build_enrollment_schedule,
    "Entrance Examination": build_entrance_exam,
    "Failed Exam/Retake": build_failed_exam,
    "Transferee Inquiry": build_transferee_inquiry,
    "Registrar Concern": build_registrar_concern,
    "Treasury Concern": build_treasury_concern,
    "Student Services Concern": build_student_services,
    "General Inquiry": build_general_inquiry,
    "Payment/Fee Concern": build_payment_fee_concern,
    "Mid-Enrollment Program Change": build_program_change,
    "Institutional USP / Program Comparison": build_institutional_usp,
}


def main():
    rows = []
    TARGET_PER_CLASS = 150  # Enforces a balanced dataset per class
    
    for intent, gen_func in GENERATORS.items():
        raw_samples = gen_func()
        
        # Apply noise and eliminate duplicates per intent class AFTER noise
        seen = set()
        unique_noisy_samples = []
        
        for text in raw_samples:
            noisy_text = apply_noise(text)
            if noisy_text not in seen:
                seen.add(noisy_text)
                unique_noisy_samples.append(noisy_text)
        
        # Subsample or cap to target size per class
        if len(unique_noisy_samples) > TARGET_PER_CLASS:
            selected = random.sample(unique_noisy_samples, TARGET_PER_CLASS)
        else:
            selected = unique_noisy_samples
            
        for text in selected:
            rows.append({"text": text, "intent": intent})

    random.shuffle(rows)

    out_path = "intents_dataset.csv"
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["text", "intent"])
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nSuccessfully generated {len(rows)} total rows across {len(GENERATORS)} intent classes.\n")
    
    counts = {}
    for r in rows:
        counts[r["intent"]] = counts.get(r["intent"], 0) + 1
        
    print("Class Distribution Summary:")
    for intent, count in sorted(counts.items()):
        print(f"  - {intent}: {count} samples")


if __name__ == "__main__":
    main()