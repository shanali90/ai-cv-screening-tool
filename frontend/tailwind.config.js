/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Geist Sans"', 'Inter', 'system-ui', '-apple-system', 'sans-serif'],
        serif: ['"Newsreader"', 'Georgia', 'serif'],
      },
      fontSize: {
        'page-title': ['28px', { lineHeight: '1.2', letterSpacing: '-0.02em', fontWeight: '600' }],
        'section-title': ['16px', { lineHeight: '1.3', letterSpacing: '-0.01em', fontWeight: '600' }],
        'body': ['14px', { lineHeight: '1.55', fontWeight: '400' }],
        'table-body': ['14px', { lineHeight: '1.4', fontWeight: '400' }],
        'score': ['15px', { lineHeight: '1', fontWeight: '600' }],
        'secondary': ['13px', { lineHeight: '1.4', fontWeight: '400' }],
        'caption': ['12px', { lineHeight: '1.3', fontWeight: '500' }],
        'drawer-score': ['38px', { lineHeight: '1', letterSpacing: '-0.02em', fontWeight: '350' }],
      },
      borderRadius: {
        DEFAULT: '6px',
        sm: '4px',
        md: '6px',
        lg: '6px',
        xl: '8px',
        '2xl': '10px',
        '3xl': '12px',
      },
      colors: {
        background: {
          light: '#FAF8F5',
          dark: '#171614',
        },
        surface: {
          light: '#FFFFFF',
          dark: '#201F1C',
        },
        surfaceSubtle: {
          light: '#F4F1EA',
          dark: '#262420',
        },
        ink: {
          DEFAULT: '#1A1A17',
          light: '#1A1A17',
          muted: '#5C5850',
          faint: '#767269',
          dark: '#EAE7E1',
          'dark-muted': '#B5B1A8',
          'dark-faint': '#969288',
        },
        border: {
          light: '#E6E1D8',
          subtle: '#EDE8E0',
          dark: '#2E2C28',
        },
        accent: {
          DEFAULT: '#1F5D50',
          hover: '#184B41',
          subtle: '#EDF5F3',
          'subtle-dark': '#19332D',
          dark: '#34A08B',
        },
        status: {
          shortlist: '#2E7D5B',
          maybe: '#D97706',
          reject: '#DC2626',
        },
      },
      transitionDuration: {
        DEFAULT: '150ms',
      },
    },
  },
  plugins: [],
}
