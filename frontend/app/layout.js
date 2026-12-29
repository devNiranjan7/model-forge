import { ClerkProvider } from "@clerk/nextjs";
import { Geist, Geist_Mono } from "next/font/google";
import BackendStatus from "./components/BackendStatus";
import "./globals.css";

const geistSans = Geist({
    variable: "--font-geist-sans",
    subsets: ["latin"],
});

const geistMono = Geist_Mono({
    variable: "--font-geist-mono",
    subsets: ["latin"],
});

export const metadata = {
    title: {
        default: "ModelForge — ML Experimentation Platform",
        template: "%s | ModelForge",
    },
    verification: {
        google: "KsG4qnMPayUCoxEZyzfKSqTzpg6dgWFYF3LeV28RkkE",
    },
    description:
        "ModelForge is a machine learning experimentation platform to analyze datasets, train and tune models, compare experiments, and generate predictions.",
    applicationName: "ModelForge",
    keywords: [
        "ModelForge",
        "Machine Learning",
        "ML Experimentation",
        "Model Training",
        "Hyperparameter Tuning",
        "Data Analysis",
        "Experiment Tracking",
    ],
    authors: [{ name: "ModelForge" }],
    openGraph: {
        title: "ModelForge — ML Experimentation Platform",
        description:
            "Analyze datasets, train machine learning models, compare experiments, and generate predictions with ModelForge.",
        siteName: "ModelForge",
        type: "website",
    },
};

export default function RootLayout({ children }) {
    return (
        <html
            lang="en"
            className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
        >
            <body className="min-h-full flex flex-col">
                <ClerkProvider>
                    <BackendStatus />
                    {children}
                </ClerkProvider>
            </body>
        </html>
    );
}
