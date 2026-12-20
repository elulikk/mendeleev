"""Genera `mendeleev_app/data/reactions.json`: el catálogo curado del laboratorio.

    .venv/Scripts/python tools/build_reactions.py

Cada reacción se escribe acá, a mano, con su ecuación; el script comprueba que esté
balanceada y que todos los reactivos existan (elementos de la tabla o compuestos del
estante) antes de escribir el JSON. La app nunca lee este archivo: solo el JSON.

Entalpías (ΔH) en kJ para la ecuación tal como está escrita, a 25 °C, redondeadas
(tablas estándar de entalpías de formación). Los avisos de peligro describen el riesgo;
nunca son instrucciones.

Animaciones: llama, explosion, brillo, burbujas, espuma, precipitado, humo, chispas,
color, lento, disolucion, nada. Colores sin amarillo (regla del proyecto): las llamas
van en naranja, ámbar oscuro o rojo.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mendeleev_app.core import chem  # noqa: E402

OUT = ROOT / "mendeleev_app" / "data" / "reactions.json"
ELEMENTS = ROOT / "mendeleev_app" / "data" / "elements.json"

# Cómo aparece cada elemento en una ecuación (moléculas de verdad).
SPECIES = {"H": "H2", "N": "N2", "O": "O2", "F": "F2", "Cl": "Cl2", "Br": "Br2", "I": "I2", "P": "P4"}

# Estante de compuestos comunes: id (= fórmula) → nombre, color, estado, nota corta.
COMPUESTOS = {
    "H2O": dict(nombre="Agua", color="#6fa8d6", estado="Líquido", nota="El solvente de casi todo."),
    "HCl": dict(nombre="Ácido clorhídrico (diluido)", color="#9fc4d4", estado="Solución",
                nota="El ácido del estómago, pero más concentrado."),
    "NaOH": dict(nombre="Soda cáustica (solución)", color="#c9d6dc", estado="Solución",
                 nota="Base fuerte: destapa cañerías."),
    "NaHCO3": dict(nombre="Bicarbonato de sodio", color="#f1ede4", estado="Sólido", nota="El de la cocina."),
    "CH3COOH": dict(nombre="Vinagre (ácido acético)", color="#d8c9b0", estado="Líquido", nota="Ácido débil."),
    "H2O2": dict(nombre="Agua oxigenada", color="#b7d3e2", estado="Líquido",
                 nota="Se descompone sola, despacio; un catalizador la apura."),
    "CaCO3": dict(nombre="Tiza o mármol (carbonato de calcio)", color="#ece6da", estado="Sólido",
                  nota="También cáscaras de huevo y conchillas."),
    "AgNO3": dict(nombre="Nitrato de plata (solución)", color="#d4dbe0", estado="Solución",
                  nota="Mancha la piel de negro con la luz."),
    "CuSO4": dict(nombre="Sulfato de cobre (solución)", color="#2f7fc0", estado="Solución",
                  nota="Azul intenso: se usa en piletas y viñedos."),
    "NaCl": dict(nombre="Sal de mesa (cloruro de sodio)", color="#f3f1ec", estado="Sólido", nota="La de la cocina."),
    "CO2": dict(nombre="Dióxido de carbono", color="#cfd6da", estado="Gas", nota="El gas de las burbujas de la soda."),
    "CH4": dict(nombre="Gas natural (metano)", color="#b9c7d0", estado="Gas", nota="El gas de red de la cocina."),
    "C3H8": dict(nombre="Gas envasado (propano)", color="#c4ccd2", estado="Gas", nota="El de la garrafa."),
    "C2H5OH": dict(nombre="Alcohol etílico", color="#dfe6ea", estado="Líquido", nota="El alcohol fino de la farmacia."),
}


def R(ecuacion: str | None, producto: str, formula: str, tipo: str, dh: float | None, anim: str, color: str,
      final: str | None, *, reactivos: list[str] | None = None, texto: str | None = None,
      t_min: float | None = None, chispa: bool = False, catalizador: str | None = None, p_min: float | None = None,
      estado: str = "Sólido", fus: float | None = None, eb: float | None = None, usos: str = "",
      peligro: int = 0, aviso: str = "", nota: str = "", reacciona: bool = True, simple: str = "") -> dict:
    """Una reacción del catálogo. `chispa=True`: una chispa o llama alcanza para arrancarla
    aunque la temperatura sea menor a `t_min`. `simple`: qué pasó y por qué, con una analogía, para un
    chico de 10 años (sin fórmulas); si falta, la app usa la plantilla del tipo de reacción."""
    return dict(ecuacion=ecuacion, texto=texto, reactivos=reactivos, producto=producto, formula=formula, tipo=tipo,
                dh=dh, anim=anim, color=color, final=final, t_min=t_min, chispa=chispa, catalizador=catalizador,
                p_min=p_min, estado=estado, fus=fus, eb=eb, usos=usos, peligro=peligro, aviso=aviso, nota=nota,
                reacciona=reacciona, simple=simple)


FLAMA = "#e8742a"      # naranja
AMBAR = "#b8611c"      # ámbar oscuro
ROJO = "#c0392b"
HUMO = "#8a8580"

REACCIONES = [
    # ---------------------------------------------------------------- síntesis con halógenos
    R("2 Na + Cl2 -> 2 NaCl", "Cloruro de sodio", "NaCl", "Síntesis (redox)", -822, "llama", FLAMA, "#f3f1ec",
      fus=801, eb=1465, usos="Es la sal de mesa: conserva alimentos, da sabor, derrite el hielo de las rutas.",
      peligro=3, aviso="El sodio arde y el cloro es un gas tóxico: juntos dan una llama violenta.",
      nota="Dos sustancias peligrosas forman algo que comemos todos los días.",
      simple=("El sodio tiene un pedacito de más (un electrón) que le sobra y el cloro anda desesperado por "
              "conseguir uno: el sodio se lo regala y quedan pegados como dos imanes. Lo increíble: dos cosas "
              "peligrosas forman la sal que le ponés a la comida.")),
    R("2 K + Cl2 -> 2 KCl", "Cloruro de potasio", "KCl", "Síntesis (redox)", -873, "llama", "#9b59d0", "#f1eef2",
      fus=770, eb=1420, usos="Fertilizante, sustituto de la sal para dietas con poco sodio.",
      peligro=3, aviso="Reacción violenta con llama violeta; el cloro es tóxico.",
      simple=("Es como el sodio con el cloro, pero más apurado: el potasio suelta su electrón todavía más fácil, "
              "por eso la llama es más fuerte y sale violeta. Lo que queda es una sal parecida a la de mesa, un "
              "poco amarga.")),
    R("H2 + Cl2 -> 2 HCl", "Cloruro de hidrógeno", "HCl", "Síntesis (redox)", -184.6, "explosion", FLAMA, None,
      t_min=250, chispa=True, estado="Gas", fus=-114, eb=-85,
      usos="Disuelto en agua es el ácido clorhídrico (o muriático).",
      peligro=3, aviso="La mezcla explota con una chispa o con luz fuerte; el gas que sale es corrosivo.",
      nota="Con luz solar directa la mezcla puede explotar sola.",
      simple=("El hidrógeno y el cloro pueden estar juntos tranquilos en la oscuridad, como fichas de dominó "
              "paradas en fila. Una chispa o un rayo de sol empuja la primera y caen todas de golpe: ¡pum!")),
    R("H2 + F2 -> 2 HF", "Fluoruro de hidrógeno", "HF", "Síntesis (redox)", -546.6, "explosion", ROJO, None,
      estado="Gas", fus=-83.6, eb=19.5, usos="Grabar vidrio, fabricar teflón y refrigerantes.",
      peligro=3, aviso="Explota incluso en la oscuridad y a −200 °C; el producto ataca hueso y vidrio.",
      nota="El flúor es el elemento más reactivo que hay.",
      simple=("El flúor es el más ansioso de todos los elementos: le arranca un electrón a cualquiera. Con el "
              "hidrógeno ni siquiera necesita un empujón: se juntan de golpe apenas se tocan, aunque esté oscuro y "
              "helado.")),
    R("2 Al + 3 Br2 -> 2 AlBr3", "Bromuro de aluminio", "AlBr3", "Síntesis (redox)", -1054, "chispas", AMBAR,
      "#e9e2d6", fus=97.5, eb=255, usos="Catalizador en química orgánica.",
      peligro=3, aviso="Chispas y humo marrón de bromo: tóxico y corrosivo.",
      simple=("El aluminio y el bromo se tienen tantas ganas que no esperan nada: apenas se tocan saltan chispas, "
              "como dos imanes fuertes que se pegan de un golpe y hacen ruido.")),
    R("2 Al + 3 I2 -> 2 AlI3", "Yoduro de aluminio", "AlI3", "Síntesis (redox)", -627.6, "humo", "#7a3f9a",
      "#d9cfc4", catalizador="unas gotas de agua", fus=188, eb=382, usos="Química orgánica (romper éteres).",
      peligro=2, aviso="Sale una nube violeta de vapor de yodo, irritante.",
      nota="El agua no participa: solo la arranca. Por eso es un catalizador.",
      simple=("El aluminio y el yodo en polvo están juntos sin hacer nada, como dos chicos que no se animan a "
              "hablarse. Una gota de agua los presenta y arrancan; el agua no se queda con nada. Se calientan tanto"
              " que el yodo que sobra se escapa como humo violeta.")),
    R("Cu + Cl2 -> CuCl2", "Cloruro de cobre (II)", "CuCl2", "Síntesis (redox)", -220.1, "humo", "#3f9f6f",
      "#5b8f6a", t_min=300, chispa=True, fus=498, eb=993, usos="Pirotecnia (llamas verde-azuladas), tintes.",
      peligro=2, aviso="El cloro es tóxico.",
      simple=("Con calor, el cloro le saca dos electrones a cada átomo de cobre y quedan pegados. Se forma un polvo"
              " verde azulado: ese mismo compuesto es el que pinta de verde los fuegos artificiales.")),
    R("2 Fe + 3 Cl2 -> 2 FeCl3", "Cloruro de hierro (III)", "FeCl3", "Síntesis (redox)", -799, "humo", "#7a4a2a",
      "#6e3b22", t_min=250, chispa=True, fus=307.6, eb=316,
      usos="Grabar plaquetas de circuitos, potabilizar agua.", peligro=2, aviso="Humo marrón; el cloro es tóxico.",
      simple=("El hierro caliente, metido en cloro, se pone a brillar como una brasa y larga un humo marrón. Ese "
              "humo es una sal nueva que se usa para «comerse» el cobre y dibujar los caminitos de las plaquetas de"
              " los aparatos.")),
    R("Xe + F2 -> XeF2", "Difluoruro de xenón", "XeF2", "Síntesis (redox)", -108, "brillo", "#8fa6d9", "#f2f2f4",
      t_min=400, fus=128.6, eb=None, usos="Grabado de chips de silicio.",
      peligro=3, aviso="El flúor es extremadamente corrosivo y tóxico.",
      nota="Hasta 1962 se creía que los gases nobles no formaban compuestos.",
      simple=("El xenón es un gas noble: no se junta con nadie, como el chico que nunca quiere jugar. Pero el flúor"
              " es tan insistente que, con calor, lo convence. Fue una sorpresa enorme: hasta 1962 se creía que era"
              " imposible.")),
    # ---------------------------------------------------------------- combustiones y óxidos
    R("2 H2 + O2 -> 2 H2O", "Agua", "H2O", "Combustión (síntesis)", -571.6, "explosion", FLAMA, "#6fa8d6",
      t_min=500, chispa=True, estado="Líquido", fus=0, eb=100,
      usos="Combustible de cohetes y de autos a hidrógeno: el escape es solo vapor de agua.",
      peligro=3, aviso="La mezcla explota con cualquier chispa (fue lo que pasó con el dirigible Hindenburg).",
      nota="Un estallido con un «¡pop!»: la prueba escolar de que había hidrógeno."),
    R("C + O2 -> CO2", "Dióxido de carbono", "CO2", "Combustión", -393.5, "llama", AMBAR, None,
      t_min=700, chispa=True, estado="Gas", fus=-78.5, eb=-78.5,
      usos="Las burbujas de la soda, extintores, hielo seco.",
      peligro=1, aviso="En lugares cerrados la combustión incompleta da monóxido de carbono, que mata sin olor.",
      nota="Es lo que pasa en una parrilla con carbón."),
    R("S + O2 -> SO2", "Dióxido de azufre", "SO2", "Combustión", -296.8, "llama", "#4a63d0", None,
      t_min=250, chispa=True, estado="Gas", fus=-72, eb=-10, usos="Conservante del vino y de frutas secas.",
      peligro=2, aviso="Gas sofocante e irritante; causa lluvia ácida.", nota="El azufre arde con una llama azul."),
    R("2 Mg + O2 -> 2 MgO", "Óxido de magnesio", "MgO", "Combustión", -1203.2, "brillo", "#f4f1ff", "#f2f0ec",
      t_min=650, chispa=True, fus=2852, eb=3600, usos="Bengalas, flashes antiguos de fotografía, ladrillos refractarios.",
      peligro=2, aviso="La luz es tan intensa que daña la vista; no se apaga con agua.",
      nota="Arde a unos 3.000 °C con luz blanca enceguecedora."),
    R("4 Al + 3 O2 -> 2 Al2O3", "Óxido de aluminio", "Al2O3", "Combustión", -3351.4, "brillo", "#f6efe6", "#efece6",
      t_min=1000, chispa=True, fus=2072, eb=2977, usos="Abrasivos (corindón), el rubí y el zafiro son esto con impurezas.",
      peligro=2, aviso="El aluminio en polvo puede explotar; en bloque solo se cubre de una capa protectora.",
      nota="Por esa capa de óxido una olla de aluminio no se oxida más."),
    R("4 Fe + 3 O2 -> 2 Fe2O3", "Óxido de hierro (III)", "Fe2O3", "Oxidación lenta", -1648.4, "lento", "#8a3b1e",
      "#8a3b1e", fus=1565, usos="Pigmento rojo (ocre), pulido de vidrios; es el óxido de la herrumbre.",
      peligro=0, nota="Con humedad tarda días o años: la animación va acelerada. En lana de acero sí arde."),
    R("2 Cu + O2 -> 2 CuO", "Óxido de cobre (II)", "CuO", "Oxidación", -314.6, "color", "#2b2420", "#2b2420",
      t_min=300, fus=1326, usos="Pigmento negro y verde en cerámica, baterías.", peligro=0,
      nota="Al calentarlo, el cobre rojizo se pone negro."),
    R("2 Ca + O2 -> 2 CaO", "Óxido de calcio (cal viva)", "CaO", "Combustión", -1270.2, "llama", ROJO, "#f0ede6",
      t_min=500, chispa=True, fus=2613, eb=2850, usos="Cal para construcción, fabricar acero y cemento.",
      peligro=2, aviso="La cal viva quema la piel y se calienta mucho con agua.", nota="El calcio arde con llama rojo anaranjada."),
    R("4 Li + O2 -> 2 Li2O", "Óxido de litio", "Li2O", "Combustión", -1195.8, "llama", "#c0304a", "#f2eeee",
      t_min=180, chispa=True, fus=1438, usos="Vidrios y cerámicas especiales, baterías.",
      peligro=2, aviso="El litio encendido no se apaga con agua.", nota="Llama rojo carmín, típica del litio."),
    R("4 Na + O2 -> 2 Na2O", "Óxido de sodio", "Na2O", "Oxidación", -828.4, "lento", "#9a958e", "#e6e3de",
      fus=1132, usos="Vidrio común (se agrega como carbonato).", peligro=2,
      aviso="El sodio se guarda bajo aceite: al aire se empaña en segundos y con agua reacciona violento.",
      nota="Un corte fresco de sodio brilla como plata y en segundos se pone gris."),
    R("2 Hg + O2 -> 2 HgO", "Óxido de mercurio (II)", "HgO", "Oxidación", -181.6, "color", "#b8401f", "#b8401f",
      t_min=350, fus=500, usos="Históricamente, pilas de botón.", peligro=3,
      aviso="Los vapores de mercurio son muy tóxicos.",
      nota="Al revés (calentándolo más) Lavoisier y Priestley descubrieron el oxígeno."),
    R("2 Pb + O2 -> 2 PbO", "Óxido de plomo (II)", "PbO", "Oxidación", -438, "color", "#b5651d", "#b5651d",
      t_min=600, fus=888, eb=1470, usos="Vidrio «cristal», baterías de auto.", peligro=3,
      aviso="El plomo y sus vapores son tóxicos y se acumulan en el cuerpo."),
    R("P4 + 5 O2 -> P4O10", "Decaóxido de fósforo", "P4O10", "Combustión", -2984, "llama", "#e9e4f2", "#f4f2f0",
      t_min=30, chispa=True, fus=340, usos="Secante muy potente, fabricar ácido fosfórico (gaseosas cola).",
      peligro=3, aviso="El fósforo blanco se enciende solo al aire y sus quemaduras son gravísimas.",
      nota="Brilla en la oscuridad mientras se oxida: de ahí su nombre, «portador de luz»."),
    R("N2 + O2 -> 2 NO", "Monóxido de nitrógeno", "NO", "Síntesis (endotérmica)", 182.6, "chispas", "#8fa6d9", None,
      t_min=2000, estado="Gas", fus=-164, eb=-152, usos="Señal química en el cuerpo (dilata los vasos sanguíneos).",
      peligro=2, aviso="Gas tóxico; con aire pasa a dióxido de nitrógeno, marrón.",
      nota="Pasa en los rayos y en los motores: hace falta muchísima energía.",
      simple=("El nitrógeno y el oxígeno del aire viven juntos sin pelearse, porque el nitrógeno está muy bien "
              "agarrado a sí mismo. Hace falta un golpe enorme de energía, como un rayo o el interior de un motor, "
              "para que se junte con el oxígeno. Por eso esta reacción chupa calor en vez de soltarlo.")),
    R("N2 + 3 H2 -> 2 NH3", "Amoníaco", "NH3", "Síntesis (proceso Haber-Bosch)", -91.8, "humo", "#b9c4cc", None,
      t_min=400, p_min=150, catalizador="hierro en polvo", estado="Gas", fus=-77.7, eb=-33.3,
      usos="Fertilizantes: alimenta a la mitad de la humanidad. También limpiadores.",
      peligro=2, aviso="Gas irritante y tóxico en concentración alta.",
      nota="Necesita alta presión, calor y catalizador: por eso valió un Nobel.",
      simple=("El nitrógeno del aire es como un candado doble: muy difícil de abrir. Para juntarlo con el hidrógeno"
              " hay que apretar fuerte (presión), calentar y tener un ayudante (el hierro, que es el catalizador). "
              "Así se hace el amoníaco, que se vuelve el abono de las plantas que comemos.")),
    R("CH4 + 2 O2 -> CO2 + 2 H2O", "Dióxido de carbono y agua", "CO2", "Combustión", -890.3, "llama", "#3f6fd0",
      None, t_min=580, chispa=True, estado="Gas", fus=-78.5, eb=-78.5,
      usos="Cocinar, calefaccionar y generar electricidad con el gas de red.", peligro=2,
      aviso="Con poco aire da monóxido de carbono, que mata sin olor: los artefactos necesitan ventilación.",
      nota="La llama de la hornalla es azul cuando quema bien; si se pone naranja, le falta aire."),
    R("C3H8 + 5 O2 -> 3 CO2 + 4 H2O", "Dióxido de carbono y agua", "CO2", "Combustión", -2219.9, "llama",
      "#3f6fd0", None, t_min=470, chispa=True, estado="Gas", fus=-78.5, eb=-78.5,
      usos="Garrafas, estufas y anafes donde no llega el gas de red; autoelevadores.", peligro=2,
      aviso="Es más pesado que el aire: una pérdida se junta abajo y puede explotar con una chispa.",
      nota="Rinde más del doble de calor por molécula que el metano, porque tiene más carbonos."),
    R("C2H5OH + 3 O2 -> 2 CO2 + 3 H2O", "Dióxido de carbono y agua", "CO2", "Combustión", -1366.8, "llama",
      "#4a63d0", None, t_min=365, chispa=True, estado="Gas", fus=-78.5, eb=-78.5,
      usos="Mecheros de alcohol, bioetanol en la nafta, calentadores de fondue.", peligro=2,
      aviso="La llama casi no se ve a la luz del día: es fácil quemarse sin darse cuenta.",
      nota="Arde con una llama azul pálida y limpia, casi sin humo."),
    R("Si + O2 -> SiO2", "Dióxido de silicio", "SiO2", "Combustión", -910.7, "brillo", "#f2efe8", "#efece6",
      t_min=1000, fus=1713, eb=2950, usos="Es la arena y el cuarzo: vidrio, fibra óptica.", peligro=1),
    # ---------------------------------------------------------------- metal + azufre
    R("Fe + S -> FeS", "Sulfuro de hierro (II)", "FeS", "Síntesis (redox)", -100, "brillo", AMBAR, "#3a332e",
      t_min=500, chispa=True, fus=1194, usos="Fabricar ácido sulfhídrico en laboratorio.", peligro=1,
      aviso="Si se calienta de más, sale dióxido de azufre.",
      nota="Antes de calentar es una mezcla: el hierro se separa con un imán. Después ya no.",
      simple=("Al principio es una mezcla: con un imán separás el hierro del azufre. Con calor se agarran tan "
              "fuerte que forman algo nuevo y negro que el imán ya no levanta. Es la diferencia entre una ensalada "
              "(cada cosa sigue siendo lo que era) y una torta horneada.")),
    R("Zn + S -> ZnS", "Sulfuro de cinc", "ZnS", "Síntesis (redox)", -206, "llama", "#5a8f9a", "#f1f0ea",
      t_min=450, chispa=True, fus=1850, usos="Pinturas que brillan en la oscuridad, pantallas viejas.",
      peligro=2, aviso="Reacción violenta con mucho humo.",
      simple=("El cinc y el azufre en polvo, con un poco de calor, reaccionan como una ola en la cancha: uno "
              "arranca y contagia al de al lado, hasta que todo pasa a la vez. Por eso sale una llamarada con mucho"
              " humo.")),
    R("2 Cu + S -> Cu2S", "Sulfuro de cobre (I)", "Cu2S", "Síntesis (redox)", -79.5, "brillo", AMBAR, "#2a2a2c",
      t_min=400, fus=1130, usos="Es un mineral del que se saca cobre (calcosina).", peligro=1,
      simple=("El cobre caliente se junta con el azufre y se pone negro. Es como fabricar una piedra a propósito: "
              "lo que sale es el mismo mineral que sacan de las minas para conseguir cobre.")),
    R("2 Ag + S -> Ag2S", "Sulfuro de plata", "Ag2S", "Oxidación lenta", -32.6, "lento", "#2c2a2a", "#2c2a2a",
      fus=836, usos="Es lo negro que oscurece la platería vieja.", peligro=0,
      nota="Tarda semanas con el azufre del aire (la animación va acelerada)."),
    R("Hg + S -> HgS", "Sulfuro de mercurio (bermellón)", "HgS", "Síntesis", -58.2, "color", "#b0281e", "#b0281e",
      fus=580, usos="Pigmento rojo bermellón de pinturas antiguas.", peligro=3,
      aviso="El mercurio es muy tóxico.", nota="Se usa azufre para juntar el mercurio derramado.",
      simple=("El mercurio es un metal líquido y el azufre en polvo lo atrapa: se pegan y forman un polvo rojo, "
              "como cuando tirás harina sobre una gota de miel. Por eso se echa azufre para juntar el mercurio de "
              "un termómetro roto.")),
    # ---------------------------------------------------------------- metales + agua
    R("2 Li + 2 H2O -> 2 LiOH + H2", "Hidróxido de litio", "LiOH", "Desplazamiento (redox)", -445.4, "burbujas",
      "#c0304a", "#d4e4ee", estado="Solución", fus=462, usos="Absorbe CO₂ en submarinos y naves espaciales.",
      peligro=2, aviso="Libera hidrógeno inflamable; la solución es corrosiva.",
      nota="El litio flota en el agua y burbujea tranquilo.",
      simple=("El litio es el más tranquilo de su familia: lo tirás al agua, flota y le va sacando el oxígeno de a "
              "poco, soltando burbujitas de hidrógeno. Es como un barquito que navega largando burbujas hasta "
              "gastarse.")),
    R("2 Na + 2 H2O -> 2 NaOH + H2", "Hidróxido de sodio", "NaOH", "Desplazamiento (redox)", -368.6, "llama", FLAMA,
      "#d4e4ee", estado="Solución", fus=318, eb=1388, usos="Jabón, papel, destapacañerías.",
      peligro=3, aviso="Corre por el agua, se enciende y puede estallar; la solución quema la piel.",
      simple=("El sodio le roba al agua un pedazo (oxígeno con un hidrógeno) y suelta el otro hidrógeno como gas. "
              "Lo hace tan rápido que se calienta, se derrite, corre por el agua como una bolita loca y el "
              "hidrógeno puede prenderse fuego.")),
    R("2 K + 2 H2O -> 2 KOH + H2", "Hidróxido de potasio", "KOH", "Desplazamiento (redox)", -393.2, "explosion",
      "#9b59d0", "#d4e4ee", estado="Solución", fus=406, eb=1327, usos="Jabón blando, pilas alcalinas.",
      peligro=3, aviso="Se enciende al instante con llama violeta y salpica soda cáustica.",
      simple=("El potasio es el hermano impaciente del sodio: suelta su electrón tan fácil que, apenas toca el "
              "agua, el hidrógeno que libera se enciende solo con una llama violeta. Es lo mismo que el sodio, pero"
              " con el volumen al máximo.")),
    R("2 Rb + 2 H2O -> 2 RbOH + H2", "Hidróxido de rubidio", "RbOH", "Desplazamiento (redox)", -390.8, "explosion",
      "#b03a6a", "#d4e4ee", estado="Solución", fus=301, peligro=3, aviso="Explota al tocar el agua.",
      simple=("Cuanto más abajo en la familia del sodio, más ganas de regalar su electrón. El rubidio ni espera: "
              "toca el agua y explota. Es como una fila de chicos cada vez más inquietos: el rubidio ya no aguanta "
              "quieto ni un segundo.")),
    R("2 Cs + 2 H2O -> 2 CsOH + H2", "Hidróxido de cesio", "CsOH", "Desplazamiento (redox)", -404.8, "explosion",
      FLAMA, "#d4e4ee", estado="Solución", fus=272, peligro=3,
      aviso="Explosión inmediata: rompe el recipiente.", nota="Cuanto más abajo en el grupo 1, más violento.",
      simple=("El cesio es el último de la fila y el más desesperado por soltar su electrón: apenas roza el agua "
              "explota tan fuerte que puede romper el vaso. Es la prueba de que en esta familia, cuanto más grande "
              "el átomo, más violento.")),
    R("Ca + 2 H2O -> Ca(OH)2 + H2", "Hidróxido de calcio (cal apagada)", "Ca(OH)2", "Desplazamiento (redox)",
      -431.2, "burbujas", "#e8e4dc", "#e9eef0", estado="Solución (turbia)", fus=580,
      usos="Cal para revoques, tratar suelos ácidos, cal del agua.", peligro=1,
      aviso="Libera hidrógeno; la solución irrita la piel.",
      simple=("El calcio también le saca el oxígeno al agua, pero sin apuro: burbujea parejo, como una aspirina "
              "efervescente, y el agua se pone blanca y turbia. Ese turbio es cal apagada, la misma de los revoques"
              " de las paredes.")),
    R("Mg + 2 H2O -> Mg(OH)2 + H2", "Hidróxido de magnesio", "Mg(OH)2", "Desplazamiento (redox)", -353, "burbujas",
      "#e8e4dc", "#e6ecee", t_min=80, estado="Sólido (suspensión)", fus=350,
      usos="Leche de magnesia: antiácido y laxante.", peligro=1,
      nota="En agua fría casi no pasa nada; en agua caliente burbujea.",
      simple=("En agua fría el magnesio está casi dormido: no pasa nada. Calentá el agua y se despierta: empieza a "
              "largar burbujitas de hidrógeno. Lo que queda es la leche de magnesia, el remedio blanco para la "
              "acidez de estómago.")),
    # ---------------------------------------------------------------- metales + ácido
    R("Mg + 2 HCl -> MgCl2 + H2", "Cloruro de magnesio", "MgCl2", "Desplazamiento (redox)", -462.5, "burbujas",
      "#dfe8ec", "#cfe0e8", estado="Solución", fus=714, eb=1412, usos="Tofu (cuajo), suplemento de magnesio.",
      peligro=1, aviso="Libera hidrógeno inflamable y se calienta.",
      simple=("El ácido es como un patio lleno de hidrógenos sueltos, y el magnesio, que tiene ganas de regalar "
              "electrones, se los da: los hidrógenos se juntan de a dos y salen como burbujas. El magnesio se "
              "disuelve hasta desaparecer y el vaso se calienta.")),
    R("Zn + 2 HCl -> ZnCl2 + H2", "Cloruro de cinc", "ZnCl2", "Desplazamiento (redox)", -153.8, "burbujas",
      "#dfe8ec", "#cfe0e8", estado="Solución", fus=290, eb=732, usos="Fundente para soldar con estaño.",
      peligro=1, aviso="Libera hidrógeno inflamable.", nota="La forma clásica de hacer hidrógeno en el laboratorio.",
      simple=("El cinc le cambia el lugar al hidrógeno del ácido: el cinc se queda en el líquido y el hidrógeno "
              "sale en burbujas. Es el juego de la silla: el cinc se sienta y el hidrógeno queda afuera. Así se "
              "hace hidrógeno en el laboratorio de la escuela.")),
    R("Fe + 2 HCl -> FeCl2 + H2", "Cloruro de hierro (II)", "FeCl2", "Desplazamiento (redox)", -89, "burbujas",
      "#9cc7a8", "#a8cdb0", estado="Solución (verde pálido)", fus=677, usos="Tratamiento de aguas residuales.",
      peligro=1, aviso="Libera hidrógeno inflamable.",
      simple=("El hierro también le gana el lugar al hidrógeno del ácido, pero más despacio: burbujea tranquilo y "
              "el líquido se pone verde clarito. Ese verde es el hierro disuelto, como un caramelo que se deshace y"
              " tiñe el agua.")),
    R("2 Al + 6 HCl -> 2 AlCl3 + 3 H2", "Cloruro de aluminio", "AlCl3", "Desplazamiento (redox)", -1062.8,
      "burbujas", "#dfe8ec", "#cfe0e8", estado="Solución", fus=192.4, usos="Antitranspirantes, catalizador.",
      peligro=1, aviso="Arranca lento (por la capa de óxido) y después se acelera mucho.",
      simple=("El aluminio tiene puesto un impermeable finito de óxido que lo protege. El ácido tarda en romperlo, "
              "y por eso al principio no pasa nada; cuando lo rompe, el aluminio burbujea con todas sus ganas y se "
              "calienta mucho.")),
    R("2 Na + 2 HCl -> 2 NaCl + H2", "Cloruro de sodio", "NaCl", "Desplazamiento (redox)", -480.2, "explosion",
      FLAMA, "#dfe8ec", estado="Solución", fus=801, eb=1465, usos="Sal común disuelta.",
      peligro=3, aviso="Muchísimo más violento que con agua: puede explotar.",
      simple=("Si con agua el sodio ya corría como loco, con ácido es peor: el ácido tiene muchos más hidrógenos "
              "sueltos para recibir su electrón, así que todo pasa de golpe y puede explotar. Lo que queda es sal "
              "disuelta en agua.")),
    # ---------------------------------------------------------------- desplazamiento en solución
    R("Fe + CuSO4 -> FeSO4 + Cu", "Cobre metálico (sobre el hierro)", "Cu", "Desplazamiento simple (redox)",
      -153.9, "color", "#2f7fc0", "#7fae8e", estado="Sólido", fus=1085, eb=2562,
      usos="Así se recupera cobre de soluciones en minería (cementación).", peligro=1,
      aviso="El sulfato de cobre es tóxico para peces y para tragar.",
      nota="Un clavo se cubre de cobre rojizo y la solución pasa de azul a verde.",
      simple=("Metés un clavo en un líquido azul y sale cubierto de cobre rojizo. El hierro tiene más ganas de "
              "estar disuelto que el cobre, así que le cambia el lugar: el hierro se mete en el líquido (que se "
              "pone verde) y el cobre se pega al clavo.")),
    R("Zn + CuSO4 -> ZnSO4 + Cu", "Cobre metálico", "Cu", "Desplazamiento simple (redox)", -218.7, "color",
      "#2f7fc0", "#e6ecee", estado="Sólido", fus=1085, eb=2562, usos="Es la base de la pila de Daniell.", peligro=1,
      nota="La solución pierde el azul: el cobre se deposita como un polvo marrón.",
      simple=("El cinc empuja al cobre fuera del líquido, como alguien que se sienta en tu silla y te deja parado. "
              "El cobre cae como un polvo marrón y el líquido pierde el azul. Con este mismo cambio se armó una de "
              "las primeras pilas eléctricas.")),
    R("Cu + 2 AgNO3 -> Cu(NO3)2 + 2 Ag", "Plata metálica (árbol de plata)", "Ag", "Desplazamiento simple (redox)",
      -146.4, "precipitado", "#c9ccd2", "#5d9ccc", estado="Sólido", fus=961.8, eb=2162,
      usos="Se usaba para platear espejos.", peligro=2, aviso="El nitrato de plata mancha y quema la piel.",
      nota="Sobre el alambre de cobre crecen cristales de plata como ramitas, y el líquido se pone celeste.",
      simple=("Ahora el que empuja es el cobre: tiene más ganas de estar disuelto que la plata, así que la saca del"
              " líquido. La plata se pega al alambre y crece en ramitas brillantes, como un arbolito de Navidad, "
              "mientras el líquido se pone celeste.")),
    # ---------------------------------------------------------------- en solución, sin metales sueltos
    R("CuSO4 + 2 NaOH -> Cu(OH)2↓ + Na2SO4", "Hidróxido de cobre (II)", "Cu(OH)2", "Precipitación (doble desplazamiento)",
      -62, "precipitado", "#2f7fc0", "#6fb4e0", estado="Sólido (precipitado celeste)",
      usos="Pigmento y fungicida; es el reactivo de Fehling para detectar azúcares.", peligro=2,
      aviso="La soda cáustica es corrosiva y el cobre es tóxico.",
      nota="Al instante aparece una gelatina celeste que se hunde. Si la calentás se vuelve negra (óxido de cobre)."),
    R("AgNO3 + HCl -> AgCl↓ + HNO3", "Cloruro de plata", "AgCl", "Precipitación (doble desplazamiento)", -65,
      "precipitado", "#f4f4f2", "#dfe4e6", estado="Sólido (precipitado blanco)", fus=455, eb=1547,
      usos="Prueba clásica para reconocer cloruros en una solución.", peligro=2,
      aviso="Ambos reactivos manchan y queman la piel.",
      nota="Es la misma nube blanca que con la sal, porque lo que precipita es siempre el cloruro de plata."),
    R("CH3COOH + NaOH -> CH3COONa + H2O", "Acetato de sodio", "CH3COONa", "Neutralización (ácido-base)", -55.2,
      "color", "#d8c9b0", "#dfe8ec", estado="Solución", fus=324, usos="Calentadores de manos reutilizables, conservante.",
      peligro=1, aviso="La soda cáustica es corrosiva; la mezcla se calienta.",
      nota="El vinagre pierde su acidez al encontrar la base: queda una sal."),
    R("HCl + NaOH -> NaCl + H2O", "Cloruro de sodio (agua salada)", "NaCl", "Neutralización (ácido-base)", -57.3,
      "color", "#c0392b", "#dfe8ec", estado="Solución", fus=801, eb=1465,
      usos="Así se neutralizan derrames de ácido o de base.", peligro=2,
      aviso="Ambos reactivos son corrosivos; la mezcla se calienta.",
      nota="Con un indicador (fenolftaleína) el rosado desaparece justo al neutralizar."),
    R("AgNO3 + NaCl -> AgCl↓ + NaNO3", "Cloruro de plata", "AgCl", "Precipitación (doble desplazamiento)", -65.5,
      "precipitado", "#f4f4f2", "#dfe4e6", estado="Sólido (precipitado blanco)", fus=455, eb=1547,
      usos="Papel fotográfico antiguo: se oscurece con la luz.", peligro=1, aviso="El nitrato de plata mancha la piel.",
      nota="Aparece al instante una nube blanca que se va al fondo."),
    R("NaHCO3 + CH3COOH -> CH3COONa + H2O + CO2↑", "Dióxido de carbono (espuma)", "CO2", "Ácido-base (con gas)", 4,
      "espuma", "#f1ede4", "#e6dfd2", estado="Gas", fus=-78.5, eb=-78.5,
      usos="El volcán de la feria de ciencias; también cómo leuda la masa con polvo de hornear.", peligro=0,
      nota="Absorbe un poquito de calor: el vaso se enfría."),
    R("CaCO3 + 2 HCl -> CaCl2 + H2O + CO2↑", "Dióxido de carbono", "CO2", "Ácido-base (con gas)", -14.4, "burbujas",
      "#ece6da", "#dfe8ec", estado="Gas", fus=-78.5, eb=-78.5,
      usos="Así se reconoce la caliza en geología: hace efervescencia con ácido.", peligro=1,
      aviso="El ácido clorhídrico es corrosivo.", nota="La lluvia ácida gasta las estatuas de mármol igual."),
    R("2 H2O2 -> 2 H2O + O2↑", "Oxígeno (espuma)", "O2", "Descomposición (catalizada)", -196, "espuma", "#efe9f2",
      "#e8eef2", catalizador="dióxido de manganeso o yoduro de potasio", estado="Gas", fus=-218.8, eb=-183,
      usos="Desinfectar heridas: la espuma es oxígeno que libera una enzima de la sangre.", peligro=1,
      aviso="Concentrada quema la piel; la espuma sale caliente.",
      nota="Con detergente se hace la «pasta de dientes de elefante»."),
    R("CaCO3 -> CaO + CO2↑", "Óxido de calcio (cal viva)", "CaO", "Descomposición térmica", 178.3, "humo", HUMO,
      "#f0ede6", t_min=840, fus=2613, eb=2850, usos="Hornos de cal: el primer paso para hacer cemento.", peligro=1,
      nota="Endotérmica: hay que darle calor todo el tiempo para que siga."),
    R("2 Mg + CO2 -> 2 MgO + C", "Óxido de magnesio (con hollín)", "MgO", "Redox", -809.7, "brillo", "#f4f1ff",
      "#cfcac4", t_min=650, chispa=True, fus=2852, eb=3600, usos="Demuestra por qué el magnesio no se apaga con CO₂.",
      peligro=2, aviso="Luz enceguecedora; un matafuegos de CO₂ no lo apaga.",
      nota="El magnesio sigue ardiendo dentro del dióxido de carbono y deja manchas negras de carbono."),
    # ---------------------------------------------------------------- mezclas sin reacción química
    R(None, "Agua salada", "NaCl", "Disolución (cambio físico)", 3.9, "disolucion", "#f3f1ec", "#cfe1ec",
      reactivos=["NaCl", "H2O"], texto="NaCl (s) → Na⁺ (ac) + Cl⁻ (ac)", estado="Solución",
      usos="Salmuera: conservar alimentos.", peligro=0,
      nota="No es una reacción química: los iones se separan pero no se forma nada nuevo. Evaporando, vuelve la sal."),
    R(None, "Sin reacción", "", "No reacciona", None, "nada", "#9a958e", None, reactivos=["Cu", "HCl"],
      reacciona=False, peligro=1,
      nota="El cobre es menos reactivo que el hidrógeno: el ácido clorhídrico solo no lo ataca."),
    R(None, "Sin reacción", "", "No reacciona", None, "nada", "#9a958e", None, reactivos=["Au", "HCl"],
      reacciona=False, nota="El oro no se disuelve en casi ningún ácido: por eso los objetos de oro duran milenios."),
    R(None, "Sin reacción", "", "No reacciona", None, "nada", "#9a958e", None, reactivos=["Au", "O"],
      reacciona=False, nota="El oro no se oxida: las monedas de oro hundidas salen brillando."),
]

# Explicación en palabras simples para el resto del catálogo. Se conserva junto
# al generador para que regenerar reactions.json no borre el trabajo editorial.
EXPLICACIONES_SIMPLES = {
    "H+O": "Una chispa ayuda al hidrógeno y al oxígeno a juntarse y formar agua. Es como encajar dos tipos de piezas para armar algo nuevo.",
    "C+O": "El carbón se combina con el oxígeno y se transforma en dióxido de carbono, un gas que no se ve. Al quemarse, libera calor.",
    "O+S": "Al arder, el azufre se combina con el oxígeno y forma un gas de olor fuerte. Es como cuando una pieza se une al aire y cambia por completo.",
    "Mg+O": "La cinta de magnesio arde con una luz blanca intensa y se vuelve un polvo blanco. El metal se unió al oxígeno del aire.",
    "Al+O": "El aluminio calentado se combina con el oxígeno y forma un sólido claro. El oxígeno queda unido al metal, como una capa nueva de armadura.",
    "Fe+O": "El hierro se combina lentamente con el oxígeno y termina cubierto de óxido rojizo. Es el mismo proceso que va ennegreciendo o enrojeciendo una reja con el tiempo.",
    "Cu+O": "Al calentarse, el cobre se combina con oxígeno y su superficie se oscurece. Es como si el metal se pusiera una capa nueva encima.",
    "Ca+O": "El calcio arde y se combina con el oxígeno para formar cal viva. Dos sustancias se unen y aparece un polvo nuevo, con propiedades distintas.",
    "Li+O": "El litio se combina con el oxígeno y queda convertido en un polvo claro. El metal entrega electrones y el oxígeno los recibe, como un pase de mano en mano.",
    "Na+O": "El sodio se combina con el oxígeno y forma un sólido nuevo. El metal y el gas dejan de estar por separado, como piezas que encajan.",
    "Hg+O": "Al calentarlo, el mercurio se combina con oxígeno y forma un sólido rojizo. El cambio muestra que el metal quedó unido al oxígeno.",
    "O+Pb": "El plomo se combina con oxígeno y forma un óxido. Es una transformación lenta: el metal va incorporando oxígeno, como una superficie que se cubre con el tiempo.",
    "O+P": "El fósforo arde y se combina con mucho oxígeno; aparece un humo blanco que forma un sólido al enfriarse. El aire aporta una de las piezas del producto.",
    "CH4+O": "Al quemarse bien, el gas natural se combina con oxígeno y produce dióxido de carbono, agua y calor. Como una fogata, pero con el combustible mezclándose con el aire.",
    "C2H5OH+O": "El alcohol se quema con oxígeno y se transforma en dióxido de carbono y agua, mientras libera calor. La llama convierte el combustible en sustancias nuevas.",
    "C3H8+O": "El gas de garrafa se quema con oxígeno y forma dióxido de carbono y agua. Es la llama de la cocina: el gas cambia y entrega calor.",
    "O+Si": "El silicio se combina con oxígeno y forma sílice, el material del cuarzo y la arena. Dos elementos se unen para construir un sólido muy distinto.",
    "Ag+S": "La plata se combina lentamente con compuestos de azufre del ambiente y se oscurece. Es como una pátina que aparece en la superficie con el paso del tiempo.",
    "CuSO4+NaOH": "Al mezclar estos líquidos aparece un sólido celeste que antes no estaba. Las sustancias intercambian compañeros y uno de los nuevos productos no se disuelve: cae como nieve en un vaso.",
    "AgNO3+HCl": "Dos líquidos transparentes forman enseguida un sólido blanco. Al cambiar de compañeros, la plata y el cloro se juntan y dejan de disolverse en el agua.",
    "CH3COOH+NaOH": "El vinagre y la soda cáustica se neutralizan y forman una sal disuelta y agua. Es parecido a emparejar dos piezas que se compensan: el ácido pierde su acidez.",
    "HCl+NaOH": "El ácido y la base se neutralizan: quedan agua y sal disuelta. Como cuando dos equipos opuestos se emparejan y ninguno conserva su fuerza original.",
    "AgNO3+NaCl": "Al juntar las soluciones aparece una nube blanca de cloruro de plata. La plata y el cloro se encuentran y forman un sólido que el agua no puede mantener mezclado.",
    "CH3COOH+NaHCO3": "El vinagre y el bicarbonato hacen espuma porque producen dióxido de carbono, el mismo gas de las burbujas. El gas se escapa y empuja el líquido hacia arriba.",
    "CaCO3+HCl": "El ácido toca la tiza o el mármol y salen burbujas de dióxido de carbono. Esas burbujas son una pista visible de que el sólido se está transformando.",
    "H2O2": "El agua oxigenada se separa en agua y oxígeno; el catalizador hace que pase más rápido. Las burbujas son el gas que se libera, como aire escapando de una bebida.",
    "CaCO3": "Con mucho calor, la piedra caliza se separa en cal viva y dióxido de carbono. Es como desarmar un bloque usando calor para que sus partes tomen caminos distintos.",
    "CO2+Mg": "El magnesio encendido puede quitarle el oxígeno al dióxido de carbono y deja carbono negro. Por eso puede seguir ardiendo incluso dentro de ese gas.",
    "H2O+NaCl": "La sal se separa en partículas diminutas al mezclarse con agua, pero sigue siendo sal. Es como repartir un montón de piezas por todo el vaso; si el agua se evapora, vuelven a juntarse.",
}


def species_to_reagent(formula: str) -> str:
    rev = {v: k for k, v in SPECIES.items()}
    return rev.get(formula.rstrip("↓↑"), formula.rstrip("↓↑"))


def main() -> None:
    elements = json.loads(ELEMENTS.read_text(encoding="utf-8"))["elements"]
    symbols = {e["symbol"] for e in elements}
    errors: list[str] = []
    seen: set[frozenset] = set()
    out = []
    for r in REACCIONES:
        if r["ecuacion"]:
            if not chem.is_balanced(r["ecuacion"]):
                errors.append(f"no balanceada: {r['ecuacion']}")
            left, right = chem.parse_equation(r["ecuacion"])
            r["reactivos"] = [species_to_reagent(f) for _k, f in left]
            r["izq"] = [[k, f.rstrip("↓↑")] for k, f in left]
            r["der"] = [[k, f.rstrip("↓↑")] for k, f in right]
            r["texto"] = r["texto"] or chem.pretty_equation(r["ecuacion"])
        r["simple"] = r["simple"] or EXPLICACIONES_SIMPLES.get("+".join(sorted(r["reactivos"] or [])), "")
        for rid in r["reactivos"]:
            if rid not in symbols and rid not in COMPUESTOS:
                errors.append(f"reactivo desconocido {rid!r} en {r['producto']}")
        key = frozenset(r["reactivos"])
        if key in seen:
            errors.append(f"reactivos repetidos: {sorted(key)}")
        seen.add(key)
        if r["simple"] and (len(r["simple"]) > 360 or not r["simple"].endswith((".", "!"))):
            errors.append(f"texto simple muy largo o sin punto final en {r['producto']}")
        if r["peligro"] not in (0, 1, 2, 3):
            errors.append(f"peligro fuera de rango en {r['producto']}")
        r["id"] = "+".join(sorted(r["reactivos"]))
        out.append({k: v for k, v in r.items() if v not in (None, "", False) or k in ("reacciona", "dh")})
    if errors:
        print("\n".join(errors))
        raise SystemExit(1)
    payload = {"species": SPECIES, "compuestos": COMPUESTOS, "reacciones": out}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(out)} reacciones y {len(COMPUESTOS)} compuestos -> {OUT.relative_to(ROOT)}")
    sin_texto = [r["id"] for r in out if r["reacciona"] and not r.get("simple")]
    if sin_texto:
        print(f"{len(sin_texto)} reacciones todavía usan la plantilla simple del tipo (falta su texto propio).")


if __name__ == "__main__":
    main()
