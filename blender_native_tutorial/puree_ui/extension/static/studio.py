"""Declarative library and optional author context. Uses the same Puree runtime."""
import excam_puree_bridge as bridge

def text(node,value):
    value=str(value)
    if node.text!=value:
        node.text=value
        node.mark_dirty()

class Studio:
    def __init__(self,app):
        self.window=app.theme.root.window
        self.body=self.window.body
        self.author=self.body.author
        self.signature=None
        self.window.header.close.click.append(lambda _:bridge.send('CLOSE'))
        self.author.drop.click.append(lambda _:bridge.send('STUDIO_BROWSE'))
        self.author.context.click.append(lambda _:bridge.send('STUDIO_CONTEXT'))
        self.author.action.click.append(lambda _:bridge.send('STUDIO_GENERATE'))

    def dispose(self):pass

    def sync(self,state):
        records=state['entries']
        selected=state.get('selected')
        sig=(selected,tuple((e['id'],e['title'],e['status'],e.get('thumbnail')) for e in records))
        if sig!=self.signature:
            cards=self.body.library.cards
            cards.clear_children()
            for e in records:
                card=cards.add_child('[library_card]',id='model_'+e['id'].replace('-','_'))
                text(card.title,e['title'])
                text(card.status,'Play tutorial' if e['status']=='ready' else e['status'])
                if e.get('thumbnail'):
                    card.thumb.img=e['thumbnail']
                    text(card.thumb,'')
                    card.thumb.mark_dirty()
                else:text(card.thumb,'▶' if e['status']=='ready' else '◇')
                card.set_property('border-color','#426e84' if e['id']==selected else '#d9e0e5')
                card.mark_dirty()
                card.click.append(lambda _,ident=e['id']:bridge.send('STUDIO_SELECT',ident))
            cards.mark_dirty()
            self.signature=sig
        entry=next((e for e in records if e['id']==selected),None)
        text(self.author.selected,entry['title'] if entry else 'No model selected')
        text(self.author.context,(entry.get('context') or 'Add design goals, constraints or teaching notes...') if entry else 'Add design goals, constraints or teaching notes...')
        text(self.author.action,'Play tutorial' if entry and entry['status']=='ready' else 'Generate tutorial')
        text(self.author.status,state.get('message',''))

def main(self,app):
    studio=Studio(app)
    bridge.bind(studio)
    studio.sync(bridge.state())
    return app
