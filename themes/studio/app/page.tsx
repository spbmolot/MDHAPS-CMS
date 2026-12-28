import { Catalog } from './catalog';
import { pageMetadata } from './metadata';

export function generateMetadata() {
  return pageMetadata('page', 'home');
}

export default function Home() {
  return <Catalog slug="home" />;
}
