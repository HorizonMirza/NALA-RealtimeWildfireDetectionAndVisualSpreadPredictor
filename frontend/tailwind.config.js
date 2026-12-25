/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      screens: {
        // Laptops where the left panel would not fit (e.g. 1920x1080 at 150% zoom)
        short: { raw: '(min-width: 1024px) and (max-height: 640px)' },
      },
      colors: {
        'bg-paper': '#FAF5E8',
        'bg-card': '#FFFFFF',
        'ink-black': '#111111',
        'pop-red': '#D93829',
        'on-pop-red': '#FFFFFF',
        'pop-yellow': '#FACC15',
        'on-pop-yellow': '#111111',
        'pop-blue': '#2563EB',
        'on-pop-blue': '#FFFFFF',
        'pop-blue-dark': '#1E3A8A',
        'on-pop-blue-dark': '#FFFFFF',
      },
      borderRadius: {
        sm: '2px',
      },
      spacing: {
        'gutter-xs': '4px',
        'gutter-sm': '8px',
        'gutter-md': '12px',
        'gutter-xl': '24px',
      },
      fontFamily: {
        display: ['"Bangers"', 'cursive', 'sans-serif'],
        headline: ['"Bangers"', 'cursive', 'sans-serif'],
        body: ['"Comic Neue"', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'monospace'],
      },
      fontSize: {
        'display-xl': ['52px', { lineHeight: '56px', letterSpacing: '2px', fontWeight: '400' }],
        'display-xl-mobile': ['32px', { lineHeight: '36px', letterSpacing: '1.5px', fontWeight: '400' }],
        'display-lg': ['40px', { lineHeight: '44px', letterSpacing: '1.5px', fontWeight: '400' }],
        'display-lg-mobile': ['28px', { lineHeight: '32px', letterSpacing: '1px', fontWeight: '400' }],
        'headline-lg': ['28px', { lineHeight: '32px', letterSpacing: '1px', fontWeight: '400' }],
        'headline-md': ['22px', { lineHeight: '26px', letterSpacing: '0.8px', fontWeight: '400' }],
        'title-md': ['16px', { lineHeight: '22px', letterSpacing: '0.4px', fontWeight: '700' }],
        'label-lg': ['14px', { lineHeight: '18px', letterSpacing: '0.6px', fontWeight: '700' }],
        'label-sm': ['12px', { lineHeight: '16px', letterSpacing: '0.6px', fontWeight: '700' }],
        'body-md': ['14px', { lineHeight: '20px', letterSpacing: '0.2px', fontWeight: '700' }],
      },
      transitionDuration: {
        snap: '100ms',
      },
    },
  },
  plugins: [],
};
