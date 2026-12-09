/// <reference types="vite/client" />
import html from '../../index.html?raw';
import favicon from '../../public/favicon.svg?raw';
import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { Footer } from '../components/ui/Footer';

it('PP10 muestra la denominación institucional', () => {
  render(<Footer />);
  expect(screen.getByText('Universitaria Tecnológica de Santander (UTS) — Bucaramanga, Colombia')).toBeVisible();
});

it('PP11 referencia el icono público incluido en el build', () => {
  expect(html).toContain('Universitaria Tecnológica de Santander (UTS)');
  expect(html).toContain('href="/favicon.svg"');
  expect(favicon).toContain('<svg');
});
