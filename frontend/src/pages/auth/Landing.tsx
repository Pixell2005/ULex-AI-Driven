import { Link } from "react-router";
import { Sparkles, BookOpen, Mic, PenLine, Headphones, ArrowRight, GraduationCap, Users, Brain } from "lucide-react";

const skills = [
  { icon: Headphones, label: "Listening", desc: "Understand spoken English through adaptive audio exercises.", color: "bg-listen-bg text-listen" },
  { icon: Mic, label: "Speaking", desc: "Practice expressing ideas with real-time feedback on delivery.", color: "bg-speak-bg text-speak" },
  { icon: BookOpen, label: "Reading", desc: "Build comprehension and analytical reading at your level.", color: "bg-read-bg text-read" },
  { icon: PenLine, label: "Writing", desc: "Develop written communication from paragraphs to essays.", color: "bg-write-bg text-write" },
];

const features = [
  { icon: Brain, title: "AI-Personalized Exercises", desc: "Every practice session is generated fresh — adapted to your level and selected material." },
  { icon: BookOpen, title: "Structured Learning Materials", desc: "Teachers organize PDF materials into chapters. Students freely choose what to practice." },
  { icon: GraduationCap, title: "Level-Adaptive Practice", desc: "Your current learning level shapes the difficulty, so practice is always meaningful." },
  { icon: Users, title: "Teacher & Admin Support", desc: "Teachers monitor progress, submit level recommendations, and manage learning resources." },
];

export default function Landing() {
  return (
    <div className="min-h-full bg-white font-sans">
      {/* Nav */}
      <header className="sticky top-0 z-30 bg-white/90 backdrop-blur border-b border-gray-100" style={{ paddingTop: "env(safe-area-inset-top)" }}>
        <div className="max-w-6xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-brand-600 flex items-center justify-center">
              <Sparkles size={16} className="text-white" />
            </div>
            <span className="text-lg font-bold text-gray-900 tracking-tight">ULex</span>
          </div>
          <div className="flex items-center gap-3">
            <Link to="/login" className="text-sm font-500 text-gray-600 hover:text-gray-900 transition-colors px-4 py-2">
              Sign In
            </Link>
            <Link to="/login" className="text-sm font-600 bg-brand-600 text-white px-4 py-2 rounded-xl hover:bg-brand-700 transition-colors">
              Get Started
            </Link>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="max-w-6xl mx-auto px-6 pt-20 pb-24 text-center">
        <div className="inline-flex items-center gap-2 bg-brand-50 text-brand-700 text-xs font-600 px-3 py-1.5 rounded-full mb-8 border border-brand-100">
          <Sparkles size={12} />
          AI-Driven English Learning
        </div>
        <h1 className="text-5xl sm:text-6xl font-800 text-gray-900 leading-tight tracking-tight mb-6">
          Learn English at{" "}
          <span className="text-brand-600">your pace,</span>
          <br />
          your level.
        </h1>
        <p className="text-lg text-gray-500 max-w-2xl mx-auto leading-relaxed mb-10">
          ULex is a personalized English learning platform for students of Universitas Klabat. Practice listening, speaking, reading, and writing — with exercises adapted to your current level.
        </p>
        <div className="flex items-center justify-center gap-4 flex-wrap">
          <Link
            to="/login"
            className="inline-flex items-center gap-2 bg-brand-600 text-white px-6 py-3 rounded-xl font-600 text-sm hover:bg-brand-700 transition-colors shadow-md shadow-brand-200"
          >
            Get Started <ArrowRight size={16} />
          </Link>
          <Link
            to="/login"
            className="inline-flex items-center gap-2 text-gray-600 border border-gray-200 bg-white px-6 py-3 rounded-xl font-500 text-sm hover:bg-gray-50 transition-colors"
          >
            Sign In
          </Link>
        </div>
        <p className="mt-4 text-xs text-gray-400">For UPT Bahasa Universitas Klabat students and staff</p>
      </section>

      {/* Skills */}
      <section className="bg-page py-20">
        <div className="max-w-6xl mx-auto px-6">
          <div className="text-center mb-12">
            <h2 className="text-3xl font-800 text-gray-900 mb-3">Practice all four core skills</h2>
            <p className="text-gray-500">Choose what you want to practice — no locked levels, no fixed order.</p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {skills.map(({ icon: Icon, label, desc, color }) => (
              <div key={label} className="bg-white rounded-2xl p-6 border border-gray-100 hover:shadow-md hover:-translate-y-0.5 transition-all duration-200">
                <div className={`w-10 h-10 rounded-xl flex items-center justify-center mb-4 ${color}`}>
                  <Icon size={20} />
                </div>
                <h3 className="font-700 text-gray-900 mb-1.5">{label}</h3>
                <p className="text-sm text-gray-500 leading-relaxed">{desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* How it works */}
      <section className="py-20">
        <div className="max-w-6xl mx-auto px-6">
          <div className="text-center mb-12">
            <h2 className="text-3xl font-800 text-gray-900 mb-3">How ULex works</h2>
            <p className="text-gray-500">A simple, flexible learning path designed for university students.</p>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            {[
              { step: "01", title: "Choose a chapter & material", desc: "Browse available learning materials uploaded by your teacher." },
              { step: "02", title: "Select a skill", desc: "Pick one of four skills: Listening, Speaking, Reading, or Writing." },
              { step: "03", title: "Generate your practice", desc: "AI creates a personalized exercise adapted to your current level." },
              { step: "04", title: "Complete & review", desc: "Submit your answers and receive detailed feedback on your performance." },
            ].map(({ step, title, desc }) => (
              <div key={step} className="relative">
                <div className="text-5xl font-800 text-brand-100 mb-3">{step}</div>
                <h3 className="font-700 text-gray-900 mb-2">{title}</h3>
                <p className="text-sm text-gray-500 leading-relaxed">{desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Features */}
      <section className="bg-page py-20">
        <div className="max-w-6xl mx-auto px-6">
          <div className="text-center mb-12">
            <h2 className="text-3xl font-800 text-gray-900 mb-3">Built for the university context</h2>
            <p className="text-gray-500">ULex supports students, teachers, and administrators with purpose-built tools.</p>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {features.map(({ icon: Icon, title, desc }) => (
              <div key={title} className="bg-white rounded-2xl p-6 border border-gray-100 flex gap-4">
                <div className="w-10 h-10 rounded-xl bg-brand-50 flex items-center justify-center flex-shrink-0">
                  <Icon size={20} className="text-brand-600" />
                </div>
                <div>
                  <h3 className="font-700 text-gray-900 mb-1">{title}</h3>
                  <p className="text-sm text-gray-500 leading-relaxed">{desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-gray-100 py-8">
        <div className="max-w-6xl mx-auto px-6 flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <div className="w-6 h-6 rounded-md bg-brand-600 flex items-center justify-center">
              <Sparkles size={12} className="text-white" />
            </div>
            <span className="font-700 text-gray-700 text-sm">ULex</span>
          </div>
          <p className="text-xs text-gray-400">© 2026 UPT Bahasa Universitas Klabat. All rights reserved.</p>
        </div>
      </footer>
    </div>
  );
}
