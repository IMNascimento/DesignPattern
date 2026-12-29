// Singleton, Prototype e Flyweight no mesmo domínio: um editor de texto.

// ------------------------------------------------------------------ Singleton
// Em TypeScript/JavaScript, o módulo ES é avaliado uma vez: esta constante já é um singleton.
export const settings = { theme: "claro", debug: false };

// A forma clássica, com construtor privado e acesso estático.
export class AppSettings {
  private static instance: AppSettings | null = null;
  static created = 0;
  theme = "claro";
  debug = false;

  private constructor() {
    AppSettings.created += 1;
  }

  static getInstance(): AppSettings {
    if (AppSettings.instance === null) {
      AppSettings.instance = new AppSettings();
    }
    return AppSettings.instance;
  }

  // Só para testes: sem isso o estado vaza de um teste para o outro.
  static resetForTests(): void {
    AppSettings.instance = null;
    AppSettings.created = 0;
  }
}

// ------------------------------------------------------------------ Prototype
export interface Section {
  title: string;
  paragraphs: string[];
}

export interface Document {
  name: string;
  sections: Section[];
  meta: Record<string, unknown>;
}

// Cópia rasa: compartilha os arrays internos com o original.
export function shallow(doc: Document): Document {
  return { ...doc };
}

// Cópia profunda genérica do ambiente (Node 17+ e navegadores atuais).
export function deep(doc: Document): Document {
  return structuredClone(doc);
}

// Clonagem manual: copia só o que é mutável.
export function clone(doc: Document): Document {
  return {
    name: doc.name,
    sections: doc.sections.map((s) => ({ title: s.title, paragraphs: [...s.paragraphs] })),
    meta: { ...doc.meta },
  };
}

export class PrototypeRegistry {
  private readonly items = new Map<string, Document>();
  register(key: string, proto: Document): void {
    this.items.set(key, proto);
  }
  create(key: string): Document {
    const proto = this.items.get(key);
    if (proto === undefined) throw new Error(`protótipo desconhecido: ${key}`);
    return clone(proto);
  }
}

// ------------------------------------------------------------------ Flyweight
export interface GlyphStyle {
  readonly font: string;
  readonly size: number;
  readonly color: string;
  readonly bold: boolean;
}

export interface Glyph {
  char: string; // estado extrínseco
  x: number;
  y: number;
  style: GlyphStyle; // referência ao flyweight compartilhado
}

export class StyleFactory {
  private readonly pool = new Map<string, GlyphStyle>();

  get(font: string, size: number, color: string, bold: boolean): GlyphStyle {
    const key = `${font}|${size}|${color}|${bold}`;
    let style = this.pool.get(key);
    if (style === undefined) {
      style = Object.freeze({ font, size, color, bold });
      this.pool.set(key, style);
    }
    return style;
  }

  get size(): number {
    return this.pool.size;
  }
}
