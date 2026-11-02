export default function UniversityLogo({ className = "h-12 w-12" }: { className?: string }) {
  return <img src="/images/unklab-logo.png" alt="Universitas Klabat"
    width={48} height={48} className={"object-contain flex-shrink-0 " + className} />;
}
