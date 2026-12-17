import {
    Show,
    SignInButton,
    SignOutButton,
    SignUpButton,
    UserButton,
} from "@clerk/nextjs";

export default function DashboardHeader() {
    return (
        <header className="flex flex-wrap items-center justify-between gap-4">
            <div>
                <nav aria-label="Breadcrumb">
                    <ol className="flex items-center gap-2 text-sm text-(--muted)">
                        <li>Workspace</li>
                        <li aria-hidden="true">/</li>
                        <li aria-current="page">Overview</li>
                    </ol>
                </nav>
                <h1 className="mt-2 text-2xl font-semibold tracking-tight sm:text-3xl">
                    Good to see you.
                </h1>
                <p className="mt-2 text-sm text-(--muted)">
                    Get your data ready for machine learning.
                </p>
            </div>
            <div className="flex flex-wrap items-center gap-3">
                <Show when="signed-out">
                    <SignInButton mode="modal">
                        <button
                            type="button"
                            className="rounded-xl border border-(--border) bg-white px-4 py-2 text-sm font-medium text-(--primary) transition hover:bg-background focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-(--forest)"
                        >
                            Sign In
                        </button>
                    </SignInButton>
                    <SignUpButton mode="modal">
                        <button
                            type="button"
                            className="rounded-xl bg-(--forest) px-4 py-2 text-sm font-medium text-white transition hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-(--forest)"
                        >
                            Sign Up
                        </button>
                    </SignUpButton>
                </Show>
                <Show when="signed-in">
                    <span className="rounded-full border border-(--border) bg-white px-4 py-2 text-xs font-medium text-(--primary)">
                        Workspace ready
                    </span>
                    <SignOutButton>
                        <button
                            type="button"
                            className="rounded-xl border border-(--border) bg-white px-4 py-2 text-sm font-medium text-(--primary) transition hover:bg-background focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-(--forest)"
                        >
                            Log Out
                        </button>
                    </SignOutButton>
                    <UserButton
                        userProfileMode="modal"
                        appearance={{
                            elements: {
                                userButtonTrigger:
                                    "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-(--forest)",
                            },
                        }}
                    />
                </Show>
            </div>
        </header>
    );
}
